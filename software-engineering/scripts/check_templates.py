#!/usr/bin/env python3
"""检查 Software Engineering 文档模板中的说明、结构和变量标记。"""

from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import date
from html.parser import HTMLParser
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import document_quality as quality
from document_structures import FLEXIBLE_HEADING_TEMPLATES, MANUAL_BOUNDARIES, STRUCTURES, Section


SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOTS = (
    SKILL_ROOT / "references" / "软件工程" / "文档",
    SKILL_ROOT / "references" / "软件工程" / "测试",
    SKILL_ROOT / "references" / "软件工程" / "重构",
)
PROJECT_PAGES = ("项目介绍", "运行与部署", "产品路标", "版本历史")
PROJECT_TEMPLATES = tuple(f"软件工程/文档/项目介绍/{name}模板.md" for name in (*PROJECT_PAGES, "发布说明"))
RESEARCH_PAGES = ("1-调研概述.md", "2-调研过程.md", "3-实验报告.md")
RESEARCH_BACKLINKS = {
    "调研过程模板.md": RESEARCH_PAGES[:1],
    "实验报告模板.md": RESEARCH_PAGES[:2],
}
ITERATION_STAGES = {
    "feature": ("调研综述", "PRD", "技术方案", "测试方案", "测试报告"),
    "hotfix": ("现场分析报告", "技术方案", "测试方案", "测试报告"),
}
STAGE_TEMPLATES = {
    "调研综述": "调研综述模板.md",
    "PRD": "PRD模板.md",
    "现场分析报告": "现场分析报告模板.md",
    "技术方案": "项目变更方案模板.md",
    "测试方案": "测试方案模板.md",
    "测试报告": "迭代测试报告模板.md",
}
ITERATION_TEMPLATES = {"调研综述模板.md", "PRD模板.md", "现场分析报告模板.md", "迭代测试报告模板.md"}
ORDERED_TEMPLATES = {
    "消融试验报告模板.md", "专题设计模板.md", "调研概述模板.md", "调研过程模板.md", "实验报告模板.md", *ITERATION_TEMPLATES,
    *(Path(item).name for item in PROJECT_TEMPLATES),
}
RELEASE_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
TEMPLATES = (
    "软件工程/文档/API/API接入手册模板.md",
    "软件工程/文档/API/API文档模板.md",
    "软件工程/文档/API/API场景操作指南模板.md",
    "软件工程/文档/消息协议/消息协议模板.md",
    "软件工程/文档/方案/项目变更方案模板.md",
    "软件工程/文档/方案/技术方案实施模板.md",
    "软件工程/文档/方案/优化目标模板.md",
    "软件工程/文档/方案/兼容性分析模板.md",
    "软件工程/文档/方案/相关服务适配设计模板.md",
    *PROJECT_TEMPLATES,
    "软件工程/文档/设计/项目设计模板.md",
    "软件工程/文档/设计/专题设计模板.md",
    *(f"软件工程/文档/迭代/{name}" for name in sorted(ITERATION_TEMPLATES)),
    "软件工程/文档/调研/调研概述模板.md",
    "软件工程/文档/调研/调研过程模板.md",
    "软件工程/文档/调研/实验报告模板.md",
    "软件工程/文档/规范类/规范类文档模板.md",
    "软件工程/测试/基线测试文档模板.md",
    "软件工程/测试/测试方案模板.md",
    "软件工程/测试/测试用例表模板.md",
    "软件工程/测试/测试报告模板.md",
    "软件工程/测试/消融试验报告模板.md",
    "软件工程/重构/重构验收文档模板.md",
)
# Native Lark exports retain tables and resource tags. Their visible text is still checked.
NATIVE_MARKUP = re.compile(
    r"</?(?:table|colgroup|col|thead|tbody|tr|th|td|p|br|a|code|b|u|em|span|whiteboard|img|figure|source|sheet|bitable)(?=[\s/>])[^>]*>"
)
PLACEHOLDER = re.compile(r"(?<![A-Za-z0-9_])<([\w\u3400-\u9fff][^<>\n]{0,63})>")
STRUCTURAL_LABEL = re.compile(r"^\s*\*\*[^*]+\*\*\s*[:：]?")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
LIST_ITEM = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+")
HEADING_PARTS = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$")
TABLE_SEPARATOR = re.compile(r"^:?-+:?$")
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
INLINE_CODE = re.compile(r"(?<!\x60)(\x60+)(?!\x60).*?\1(?!\x60)")
CHAPTER_NUMBER = re.compile(r"^\d+(?:\.\d+)*[.、]?\s+")
MARKDOWN_LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\s]+)\)")
WEB_URL = re.compile(r"https?://[^\s<>\])，。；、]+")

HTTP_LABELS = ("请求参数", "响应参数", "使用示例", "错误响应")
METHOD_LABELS = ("输入", "输出", "使用示例", "错误与恢复")
REQUEST_HEADER = ["参数", "位置", "类型", "必填", "描述", "约束", "示例值"]
RESPONSE_HEADER = ["字段", "类型", "必填/出现条件", "描述", "约束", "示例值"]
NORMATIVE_TYPE_HEADER = ["类型标识", "描述", "适用范围", "约束", "详细定义"]
NORMATIVE_FIELD_HEADER = ["字段路径", "描述", "数据类型", "必填/出现条件", "约束"]
NORMATIVE_CHECK_HEADER = ["条款", "核对对象", "符合条件"]
NORMATIVE_SECTIONS = (
    "目的与适用范围", "对象与术语", "通用规则", "类型与字段规范", "符合性检查", "附录", "引用",
)
NORMATIVE_REQUIRED = ("目的与适用范围", "通用规则", "符合性检查")
RESEARCH_TABLES = {
    "方案对比": ["方案", "目标覆盖", "主要变化", "成本与限制", "适用条件"],
    "证据与复现": ["证据", "来源位置", "版本与环境", "时间范围", "覆盖限制"],
}
RESEARCH_MATRICES = {"特性矩阵": ("特性", ""), "差异与取舍": ("维度", "取舍依据")}
RESEARCH_SOURCES = ["来源", "版本", "查阅的材料", "访问日期", "链接"]
RESEARCH_NUMBERED_SOURCES = ["编号", "来源", "版本", "访问日期", "链接"]
REPORT_CASE_HEADER = ["用例", "预期", "实际", "结果", "失败原因类型"]
REPORT_COVERAGE_HEADER = ["用例", "未覆盖原因与依据"]
TABLE_INDEX_HEADER = ["键/索引名", "类型", "列及顺序", "保护的不变量或支撑的查询", "查询过滤/排序形状", "规模与批量依据"]
TABLE_QUERY_HEADER = ["所属模块与查询入口", "SQL 与关键参数", "涉及表、条件与排序", "预期索引", "执行计划与实际命中索引", "读行或锁定范围", "结论与证据"]
EXTERNAL_DEPENDENCY_HEADER = ["依赖与用途", "提供方", "复用结论与依据", "现状与缺口", "本方改动", "对方配合", "就绪条件"]
EXTERNAL_DEPENDENCY_LABELS = ("协作结论", "契约与交接", "状态与失败", "联调与发布")
KEY_DESIGN_HEADER = ["设计主题", "原有缺点", "调整方法", "具体收益", "详细设计"]
CHANGE_DETAIL_TABLES = {"缓存设计": "缓存场景", "日志设计": "Logger 与事件"}

def without_fenced_code(content: str) -> list[str]:
    """Mask frontmatter and code fences without changing line numbers."""
    lines = []
    opener = ""
    rows = content.splitlines()
    front = quality.frontmatter_end(rows)
    for i, line in enumerate(rows):
        if i < front:
            lines.append("")
            continue
        match = FENCE.match(line)
        if opener:
            lines.append("")
            if match and match[1][0] == opener[0] and len(match[1]) >= len(opener) and not match[2].strip():
                opener = ""
        elif match:
            opener = match[1]
            lines.append("")
        else:
            lines.append(line)
    return lines


def without_native_code(content: str) -> str:
    """Native code text is not prose, headings, or template placeholders."""
    return re.sub(r"<pre\b[^>]*>.*?</pre\s*>", lambda match: "\n" * match[0].count("\n"), content, flags=re.S | re.I)


def table_cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return None
    cells = [""]
    in_code = False
    inner = stripped[1:-1]
    index = 0
    while index < len(inner):
        char = inner[index]
        if char == "\\" and index + 1 < len(inner):
            cells[-1] += inner[index + 1]
            index += 2
            continue
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code:
            cells.append("")
        else:
            cells[-1] += char
        index += 1
    return [cell.strip() for cell in cells]


def table_errors(content: str, path: str) -> list[str]:
    errors: list[str] = []
    lines = without_fenced_code(content)
    index = 0
    while index + 1 < len(lines):
        header = table_cells(lines[index])
        separator = table_cells(lines[index + 1])
        if not header or not separator or not all(TABLE_SEPARATOR.fullmatch(cell) for cell in separator):
            index += 1
            continue
        expected = len(header)
        if len(separator) != expected:
            errors.append(f"{path}:{index + 2}: 表头 {expected} 列，分隔行 {len(separator)} 列")
        index += 2
        while index < len(lines):
            cells = table_cells(lines[index])
            if cells is None:
                break
            if len(cells) != expected:
                errors.append(f"{path}:{index + 1}: 表头 {expected} 列，数据行 {len(cells)} 列")
            index += 1
    return errors


def table_headers(content: str) -> list[list[str]]:
    headers = []
    lines = without_fenced_code(content)
    for line, next_line in zip(lines, lines[1:]):
        header = table_cells(line)
        separator = table_cells(next_line)
        if header and separator and len(header) == len(separator) and all(
            TABLE_SEPARATOR.fullmatch(cell) for cell in separator
        ):
            headers.append(header)
    return headers


def table_rows(content: str, header: list[str]) -> list[list[str]]:
    """Read rows only from a table whose header matches the requested contract."""
    lines = without_fenced_code(content)
    rows = []
    for index in range(len(lines) - 1):
        separator = table_cells(lines[index + 1])
        if table_cells(lines[index]) != header or not separator or not all(TABLE_SEPARATOR.fullmatch(cell) for cell in separator):
            continue
        for line in lines[index + 2:]:
            cells = table_cells(line)
            if cells is None:
                break
            rows.append(cells)
    return rows


def headings(content: str) -> list[tuple[int, str, int]]:
    result: list[tuple[int, str, int]] = []
    for index, line in enumerate(without_fenced_code(content)):
        match = HEADING_PARTS.match(line)
        if match:
            name = CHAPTER_NUMBER.sub("", match.group(2)).strip(" `")
            result.append((len(match.group(1)), name, index))
    return result


def section_body(lines: list[str], entries: list[tuple[int, str, int]], position: int) -> str:
    level, _, start = entries[position]
    end = next((line for next_level, _, line in entries[position + 1:] if next_level <= level), len(lines))
    return "\n".join(lines[start + 1:end])


def section_lead(lines: list[str], entries: list[tuple[int, str, int]], position: int) -> str:
    """Return text before a section's first child heading."""
    level, _, start = entries[position]
    end = entries[position + 1][2] if position + 1 < len(entries) else len(lines)
    return "\n".join(lines[start + 1:end])


def ancestor(entries: list[tuple[int, str, int]], position: int, level: int) -> str:
    for item_level, name, _ in reversed(entries[:position]):
        if item_level <= level:
            return name if item_level == level else ""
    return ""


def named_sections(content: str, level: int, parent_level: int | None = None, parent: str = "") -> dict[str, str]:
    lines = content.splitlines()
    entries = headings(content)
    return {
        name: section_body(lines, entries, position)
        for position, (item_level, name, _) in enumerate(entries)
        if item_level == level and (parent_level is None or ancestor(entries, position, parent_level) == parent)
    }


def project_change_design_sections() -> dict[str, str]:
    """Read allowed chapters and their table definitions from the same template."""
    source = SKILL_ROOT / "references" / "软件工程" / "文档" / "方案" / "项目变更方案模板.md"
    return named_sections(source.read_text(encoding="utf-8"), 2, 1, "设计")


def document_identity(url: str) -> tuple[str, str]:
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "", url
    return parsed.netloc.lower(), parsed.path.rstrip("/")


def has_external_links(content: str, document_urls: tuple[str, ...]) -> bool:
    document_paths = {document_identity(url) for url in document_urls}
    return any(
        document_identity(url) not in document_paths
        for line in without_fenced_code(content)
        for url in WEB_URL.findall(INLINE_CODE.sub("", line))
    )


def label_blocks(content: str, labels: tuple[str, ...]) -> list[tuple[str, str]]:
    body = "\n".join(without_fenced_code(content))
    label = "|".join(re.escape(item) for item in labels)
    matches = list(re.finditer(r"^[ \t]*\*\*(" + label + r")[:：]?\*\*[ \t]*[:：]?[ \t]*", body, re.M))
    return [
        (match[1], body[match.end() : matches[index + 1].start() if index + 1 < len(matches) else len(body)])
        for index, match in enumerate(matches)
    ]


def api_heading_blocks(body: str) -> list[tuple[str, str]]:
    """Read the four peer H5 containers of an independent HTTP operation."""
    lines = body.splitlines()
    entries = headings(without_native_code(body))
    return [(title, section_body(lines, entries, position))
            for position, (level, title, _) in enumerate(entries) if level == 5]


def check_api_operation(name: str, body: str, path: str, standalone: bool = False) -> list[str]:
    errors = []
    location = f"{path}: API“{name}”"
    if not label_blocks(body, ("设计目的",)):
        errors.append(f"{location}缺少设计目的")
    raw_lines = without_fenced_code(body)
    prose = "\n".join(raw_lines)
    protocol = re.search(
        r"^[ \t]*\*\*(?:契约形式|协议)[:：]?\*\*[ \t]*[:：]?[ \t]*(HTTP|RPC|SDK|CLI)\b",
        prose,
        re.M | re.I,
    )
    protocol_name = protocol[1].upper() if protocol else ""
    explicit_reference = label_blocks(body, ("契约引用",))
    blocks = label_blocks(body, tuple(dict.fromkeys((*HTTP_LABELS, *METHOD_LABELS))))
    # Technical plans embed API operations with bold labels. An example may
    # contain its own error response before the operation's final label.
    for nested_label in ("错误响应", "错误与恢复"):
        positions = [index for index, (label, _) in enumerate(blocks) if label == nested_label]
        if len(positions) > 1:
            keep = positions[-1]
            blocks = [
                block for index, block in enumerate(blocks)
                if block[0] != nested_label or index == keep
            ]
    if explicit_reference and not standalone:
        reference = explicit_reference[0][1].splitlines()
        first_line = next((line for line in reference if line.strip()), "")
        if not MARKDOWN_LINK.search(first_line):
            errors.append(f"{location}契约引用缺少具体操作定义的链接")
        if not blocks:
            return errors
    elif not standalone and not blocks and not protocol_name:
        # Older documents may use a standalone link to the contract section.
        operation = re.match(r"[A-Za-z][A-Za-z0-9_]*", name)
        for line in raw_lines:
            match = MARKDOWN_LINK.fullmatch(line.strip().rstrip("。"))
            if match and "#" in match[2] and match[2].split("#", 1)[1]:
                if re.search(r"契约|接口定义|操作定义", match[1]) or (
                    operation and len(operation[0]) > 4 and operation[0] in match[1]
                ):
                    return errors

    is_method = protocol_name in {"RPC", "SDK", "CLI"} or (
        not protocol_name and any(label in {"输入", "输出", "错误与恢复"} for label, _ in blocks)
    )
    labels = METHOD_LABELS if is_method else HTTP_LABELS
    if standalone and not is_method:
        heading_blocks = api_heading_blocks(body)
        seen = [title for title, _ in heading_blocks]
        if tuple(seen) != HTTP_LABELS:
            missing = [title for title in HTTP_LABELS if title not in seen]
            if missing:
                errors.append(f"{location}缺少固定容器：{'、'.join(missing)}")
            else:
                errors.append(f"{location}四个五级标题的顺序或重复与模板不一致")
        sections = dict(heading_blocks)
        request = sections.get("请求参数", "")
        response = sections.get("响应参数", "")
        no_request_fields = "无业务参数" in request and "公共" in request and MARKDOWN_LINK.search(request)
        no_response_fields = re.search(r"无响应体|不返回响应体", response)
        if REQUEST_HEADER not in table_headers(request) and not no_request_fields:
            errors.append(f"{location}缺少请求参数固定表头或无业务参数说明及公共头链接")
        if RESPONSE_HEADER not in table_headers(response) and not no_response_fields:
            errors.append(f"{location}缺少响应参数固定表头或无响应体说明")
        if not sections.get("错误响应", "").strip():
            errors.append(f"{location}的错误响应章节没有内容")
        return errors
    seen = [label for label, _ in blocks]
    if tuple(seen) != labels:
        missing = [label for label in labels if label not in seen]
        if missing:
            errors.append(f"{location}缺少固定容器：{'、'.join(missing)}")
        else:
            errors.append(f"{location}的固定容器顺序、重复或协议用语与模板不一致")
    if not is_method:
        sections = dict(blocks)
        request = sections.get("请求参数", "")
        response = sections.get("响应参数", "")
        no_request_fields = "无业务参数" in request and "公共" in request and MARKDOWN_LINK.search(request)
        no_response_fields = re.search(r"无响应体|不返回响应体", response)
        if REQUEST_HEADER not in table_headers(request) and not no_request_fields:
            errors.append(f"{location}缺少请求参数固定表头或无业务参数说明及公共头链接")
        if RESPONSE_HEADER not in table_headers(response) and not no_response_fields:
            errors.append(f"{location}缺少响应参数固定表头或无响应体说明")
    return errors


def check_api_examples(name: str, body: str, location: str) -> list[str]:
    """Check H6 examples only inside the independent API's H5 example section."""
    if not any(title in HTTP_LABELS for title, _ in api_heading_blocks(body)):
        return []  # An RPC/SDK/CLI method follows its own local contract.
    use_text = dict(api_heading_blocks(body)).get("使用示例", "")
    lines = use_text.splitlines()
    entries = headings(without_native_code(use_text))
    examples = [(position, level, title) for position, (level, title, _) in enumerate(entries)]
    if not examples:
        if not re.search(r"未验证|待核实|暂无可追溯", use_text):
            return [f"{location}: API“{name}”缺少‘示例 N：场景名称’及完整请求／响应；无实测样例时须说明未验证缺口"]
        return []

    errors: list[str] = []
    for expected_number, (position, level, title) in enumerate(examples, start=1):
        match = re.fullmatch(r"示例 ([1-9]\d*)：(.+)", title)
        if level != 6 or not match or int(match[1]) != expected_number or not match[2].strip():
            errors.append(f"{location}: API“{name}”的示例标题须按同级顺序写‘示例 N：场景名称’")
            continue
        content = section_body(lines, entries, position)
        markers = list(re.finditer(r"(?m)^\s*\*\*(请求|响应|错误响应)\*\*\s*[:：]?", content))
        fields = {marker[1]: content[marker.end():markers[index + 1].start() if index + 1 < len(markers) else len(content)].strip()
                  for index, marker in enumerate(markers)}
        if not fields.get("请求") or not fields.get("响应"):
            errors.append(f"{location}: {title}须分别填写完整请求和对应响应")
    return errors


class NativeCodeParser(HTMLParser):
    """Read the code and caption of native document blocks without changing text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[int, str, str, bool]] = []
        self.current: tuple[int, str] | None = None
        self.body: list[str] = []
        self.in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        if tag == "pre":
            attributes = dict(attrs)
            language = (attributes.get("lang") or attributes.get("language") or "").lower()
            if language == "json" and re.search(r"\bjsonc\b", attributes.get("caption") or "", re.I):
                language = "jsonc"
            self.current = (self.getpos()[0], language)
            self.body = []
            self.in_code = False
        elif self.current and tag == "code":
            self.in_code = True
        elif self.current and self.in_code and tag == "br":
            self.body.append("\n")

    def handle_data(self, data: str):
        if self.current and self.in_code:
            self.body.append(data)

    def handle_endtag(self, tag: str):
        if tag == "code":
            self.in_code = False
        elif tag == "pre" and self.current:
            start, language = self.current
            self.blocks.append((start, language, "".join(self.body), True))
            self.current = None


def json_code_blocks(content: str) -> list[tuple[int, str, str, bool]]:
    """Identify JSONC by its fence or explicit adjacent/native caption."""
    blocks = []
    lines = content.splitlines()
    opener: tuple[str, int, str] | None = None
    body: list[str] = []
    for number, line in enumerate(lines, start=1):
        match = FENCE.match(line)
        if opener is None:
            if not match:
                continue
            info = match[2].strip().split()
            language = info[0].lower() if info else ""
            caption = lines[number - 2] if number > 1 else ""
            if not caption.strip() and number > 2:
                caption = lines[number - 3]
            if language == "json" and re.search(r"\bjsonc\b", caption, re.I):
                language = "jsonc"
            opener = (match[1], number, language)
            body = []
        elif match and match[1][0] == opener[0][0] and len(match[1]) >= len(opener[0]) and not match[2].strip():
            blocks.append((opener[1], opener[2], "\n".join(body), True))
            opener = None
        else:
            body.append(line)
    if opener:
        blocks.append((opener[1], opener[2], "\n".join(body), False))
    native = NativeCodeParser()
    native.feed("\n".join(without_fenced_code(content)))
    blocks.extend(native.blocks)
    if native.current:
        blocks.append((*native.current, "".join(native.body), False))
    return [block for block in blocks if block[1] in {"json", "jsonc"}]


def strict_json_errors(content: str, label: str, *, message_types: dict[int, object] | None = None) -> list[str]:
    """Check syntax and expanded formatting; JSONC uses the pinned parser."""
    errors: list[str] = []
    jsonc_blocks = []
    for start, language, body, closed in json_code_blocks(content):
        if not closed:
            errors.append(f"{label}:{start}: {language} 代码块围栏或原生块未闭合")
            continue
        if language == "jsonc":
            jsonc_blocks.append((start, body))
            continue
        try:
            value = json.loads(body, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            formatted = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
        except (json.JSONDecodeError, ValueError) as exc:
            detail = f"第 {exc.lineno} 行，第 {exc.colno} 列" if isinstance(exc, json.JSONDecodeError) else str(exc)
            errors.append(f"{label}:{start}: json 代码块不是标准 JSON（{detail}）")
            continue
        if message_types is not None and isinstance(value, dict) and "type" in value:
            message_types[start] = value["type"]
        if body.rstrip("\n") != formatted:
            errors.append(f"{label}:{start}: json 代码块须按两空格逐层展开，与格式化结果一致")
    if jsonc_blocks:
        try:
            result = subprocess.run(
                ["node", str(Path(__file__).with_name("check_jsonc.cjs"))],
                input=json.dumps([body for _, body in jsonc_blocks]), text=True,
                capture_output=True, check=False, timeout=15,
            )
            if result.returncode:
                raise RuntimeError(result.stderr.strip() or "JSONC 校验进程失败")
            results = json.loads(result.stdout)
            if len(results) != len(jsonc_blocks):
                raise RuntimeError("JSONC 校验结果数量不一致")
            for (start, body), checked in zip(jsonc_blocks, results):
                if message_types is not None and "messageType" in checked:
                    message_types[start] = checked["messageType"]
                if "error" in checked:
                    errors.append(f"{label}:{start}: jsonc 代码块语法错误（第 {checked['line']} 行，{checked['error']}）")
                elif body.rstrip("\n") != checked["formatted"].rstrip("\n"):
                    errors.append(f"{label}:{start}: jsonc 代码块须按两空格逐层展开，与保留注释的格式化结果一致")
        except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError, KeyError) as exc:
            errors.append(f"{label}: JSONC 检查未完成：{exc}；需 Node.js，并在 Skill 的 scripts 目录执行 npm ci --ignore-scripts")
    return errors


def check_external_dependencies(body: str, path: str) -> list[str]:
    errors = []
    entries = headings(body)
    lead = "\n".join(body.splitlines()[:entries[0][2]]) if entries else body
    if EXTERNAL_DEPENDENCY_HEADER not in table_headers(lead):
        errors.append(f"{path}: 外部依赖设计缺少固定表头")
    rows = table_rows(lead, EXTERNAL_DEPENDENCY_HEADER)
    details = named_sections(body, 3)
    if not rows:
        errors.append(f"{path}: 外部依赖设计缺少依赖清单行")
    for row in rows:
        name = MARKDOWN_LINK.sub(r"\1", row[0]).strip(" `")
        if name not in details:
            errors.append(f"{path}: 外部依赖“{name}”缺少同名逐项结构")
    for name, detail in details.items():
        blocks = label_blocks(detail, EXTERNAL_DEPENDENCY_LABELS)
        if tuple(label for label, _ in blocks) != EXTERNAL_DEPENDENCY_LABELS:
            errors.append(f"{path}: 外部依赖“{name}”须依次说明协作结论、契约与交接、状态与失败、联调与发布")
        for label, text in blocks:
            if not text.strip():
                errors.append(f"{path}: 外部依赖“{name}”的“{label}”内容为空")
    return errors


def required_rows(body: str, header: list[str], location: str, errors: list[str]) -> list[list[str]]:
    if header not in table_headers(body):
        errors.append(f"{location}固定表头与模板不一致")
        return []
    rows = table_rows(body, header)
    if not rows or any(len(row) != len(header) or not all(row) for row in rows):
        errors.append(f"{location}须填写至少一条记录，每列均须有内容")
    return rows


def check_detail_table(name: str, source: str, location: str, body: str | None = None) -> list[str]:
    headers = table_headers(source)
    if (len(headers) != 1 or headers[0][0] != CHANGE_DETAIL_TABLES[name]
            or headers[0][-1] != "验证证据" or len(set(headers[0])) != len(headers[0])):
        return [f"{location}: {name}模板须保留一张完整的固定横表"]
    if body is not None and any(header != headers[0] for header in table_headers(body)):
        return [f"{location}: “{name}”固定表头与模板不一致，应为{'、'.join(headers[0])}"]
    errors = []
    required_rows(source if body is None else body, headers[0], f"{location}: “{name}”", errors)
    return errors


def check_query_plan(body: str, lead: str, path: str) -> list[str]:
    errors = []
    plan_count = table_headers(body).count(TABLE_QUERY_HEADER)
    no_queries = re.search(r"^[ \t]*无适用查询[：:；;][ \t]*\S.*$", "\n".join(without_fenced_code(lead)), re.M)
    if TABLE_QUERY_HEADER not in table_headers(lead) and not no_queries:
        errors.append(f"{path}: 逐查询计划须位于表设计章开头并使用固定表头；无适用查询时写明依据")
    if plan_count > 1:
        errors.append(f"{path}: 逐查询计划须集中维护一次")
    rows = table_rows(lead, TABLE_QUERY_HEADER)
    if plan_count and not rows:
        errors.append(f"{path}: 逐查询计划缺少查询记录")
    if any(len(row) > 1 and not row[1].strip() for row in rows):
        errors.append(f"{path}: 逐查询计划中的 SQL 与关键参数不能为空")
    if no_queries and plan_count:
        errors.append(f"{path}: 无适用查询说明与查询计划冲突")
    return errors


def check_project_change_document(content: str, path: str, document_urls: tuple[str, ...] = ()) -> list[str]:
    errors: list[str] = []
    lines = content.splitlines()
    entries = headings(content)
    top = [name for level, name, _ in entries if level == 1]
    required = ["概述", "背景", "目标", "架构", "模块", "设计"]
    if top[:6] != required or top[6:] not in ([], ["附录"], ["引用"], ["附录", "引用"]):
        errors.append(f"{path}: 一级章节须按 概述→背景→目标→架构→模块→设计 排列；附录、引用按条件置后")
    if "引用" not in top and has_external_links(content, document_urls):
        errors.append(f"{path}: 使用外部链接时须有末尾一级“引用”章节")
    allowed_design = project_change_design_sections()
    module_names = {
        name for position, (level, name, _) in enumerate(entries)
        if level == 2 and ancestor(entries, position, 1) == "模块"
    }
    for position, (level, name, _) in enumerate(entries):
        parent = ancestor(entries, position, 1)
        if parent == "设计" and level == 2 and name not in allowed_design:
            errors.append(f"{path}: 设计章存在模板外二级章节“{name}”")
        if parent == "背景" and level == 2 and name not in {"业务与系统背景", "现有能力与证据"}:
            errors.append(f"{path}: 背景章存在模板外二级章节“{name}”")
    if "背景" in top:
        background_sections = {
            name for i, (level, name, _) in enumerate(entries)
            if level == 2 and ancestor(entries, i, 1) == "背景"
        }
        for name in ("业务与系统背景", "现有能力与证据"):
            if name not in background_sections:
                errors.append(f"{path}: 背景章缺少“{name}”")
    design = next((i for i, (level, name, _) in enumerate(entries) if level == 1 and name == "设计"), None)
    if design is not None:
        body = section_body(lines, entries, design)
        table_sections = [i for i, (level, name, _) in enumerate(entries)
                          if level == 2 and name == "表设计" and ancestor(entries, i, 1) == "设计"]
        if len(table_sections) > 1:
            errors.append(f"{path}: “表设计”重复，请合并为一个二级章节")
        if table_sections or TABLE_QUERY_HEADER in table_headers(body):
            lead = "\n".join(section_lead(lines, entries, i) for i in table_sections)
            errors.extend(check_query_plan(body, lead, path))
        if not label_blocks(body, ("关键设计结论",)):
            errors.append(f"{path}: 设计章缺少固定标签“关键设计结论”")
        if KEY_DESIGN_HEADER not in table_headers(body):
            errors.append(f"{path}: 关键设计结论表头与模板不一致")
    for position, (level, name, _) in enumerate(entries):
        if ancestor(entries, position, 1) != "设计":
            continue
        parent = ancestor(entries, position, 2)
        body = section_body(lines, entries, position)
        if level == 2 and name == "外部依赖设计":
            errors.extend(check_external_dependencies(body, path))
        if level == 2 and name in CHANGE_DETAIL_TABLES:
            errors.extend(check_detail_table(name, allowed_design.get(name, ""), path, body))
        if level == 2 and name == "模型设计":
            for label in ("设计目的", "主要模型及关系总览", "UML 类图"):
                if not re.search(r"\*\*" + re.escape(label) + r"[:：]?\*\*", body):
                    errors.append(f"{path}: 模型设计缺少固定标签“{label}”")
        if level == 3 and parent in {"流程设计", "API 设计", "任务设计", "表设计"} and name not in module_names:
            errors.append(f"{path}: “{parent}”的模块“{name}”未出现在“模块”章")
        if level == 3 and parent == "模型设计":
            for label in ("设计目的", "定义与责任", "业务身份与作用域", "组成与核心属性", "关系与生命周期", "详细定义"):
                if not re.search(r"\*\*" + re.escape(label) + r"[:：]?\*\*", body):
                    errors.append(f"{path}: 模型“{name}”缺少固定标签“{label}”")
        if level == 3 and parent == "流程设计":
            if ["流程", "触发条件", "完成结果"] not in table_headers(body):
                errors.append(f"{path}: 流程模块“{name}”缺少流程清单固定表头")
        if level == 4 and parent == "流程设计" and "```mermaid" not in body and "<whiteboard" not in body:
            errors.append(f"{path}: 流程“{name}”缺少交互或分支图")
        if level == 4 and parent == "表设计":
            if not re.search(r"\*\*设计目的[:：]?\*\*", body):
                errors.append(f"{path}: 表“{name}”缺少设计目的")
            rows = table_headers(body)
            for header in (
                ["设计项", "本次设计"],
                ["字段", "描述", "数据库类型", "可空与默认值", "数据库结构约束", "业务校验与失败处理", "来源与写入方", "模型映射"],
                ["键/索引名", "类型", "列及顺序", "保护的不变量或支撑的查询", "查询过滤/排序形状", "规模与批量依据"],
                ["保留与清理", "DDL/初始化/增量迁移", "兼容与回滚边界", "验收证据"],
            ):
                if header not in rows:
                    errors.append(f"{path}: 表“{name}”缺少模板表头：{'、'.join(header)}")
        if level == 4 and parent == "API 设计":
            if not ancestor(entries, position, 3):
                errors.append(f"{path}: API“{name}”缺少三级功能模块归属")
            errors.extend(check_api_operation(name, body, path))
    return errors


def check_normative_document(content: str, path: str, template_source: bool = False) -> list[str]:
    errors: list[str] = []
    lines = content.splitlines()
    entries = headings(without_native_code(content))
    _, _, parents = structure_nodes(content)
    sections = [name for level, name, _ in entries if level == 2]
    for name in NORMATIVE_REQUIRED:
        if name not in sections:
            errors.append(f"{path}: 缺少规范类文档核心章节“{name}”")
    if len(sections) != len(set(sections)):
        errors.append(f"{path}: 规范类文档二级章节重复")
    unexpected = [name for name in sections if name not in NORMATIVE_SECTIONS]
    if unexpected:
        errors.append(f"{path}: 规范类文档存在模板外二级章节：{'、'.join(unexpected)}")
    if [name for name in sections if name in NORMATIVE_SECTIONS] != [name for name in NORMATIVE_SECTIONS if name in sections]:
        errors.append(f"{path}: 规范类文档章节顺序与模板不一致")

    by_name = {name: position for position, (level, name, _) in enumerate(entries) if level == 2}
    if not template_source:
        for name in (*NORMATIVE_REQUIRED, "对象与术语", "引用"):
            if name in by_name and not section_lead(lines, entries, by_name[name]).strip():
                errors.append(f"{path}: “{name}”章节没有实际内容")
    if "符合性检查" in by_name:
        check_body = section_lead(lines, entries, by_name["符合性检查"])
        if NORMATIVE_CHECK_HEADER not in table_headers(check_body):
            errors.append(f"{path}: “符合性检查”表头与模板不一致")
        elif not template_source and not table_rows(check_body, NORMATIVE_CHECK_HEADER):
            errors.append(f"{path}: “符合性检查”缺少判定条款")

    for position, (level, name, _) in enumerate(entries):
        if level < 3:
            continue
        parent_name = entries[parents[position]][1] if parents[position] is not None else ""
        if level != 3 or not (
            parent_name == "类型与字段规范"
            or parent_name == "附录" and name in {"用途", "示例"}
        ):
            errors.append(f"{path}:{entries[position][2] + 1}: 模板外子章节：{name}")

    if "类型与字段规范" in by_name:
        type_position = by_name["类型与字段规范"]
        lead = section_lead(lines, entries, type_position)
        headers = table_headers(lead)
        type_rows = table_rows(lead, NORMATIVE_TYPE_HEADER)
        field_rows = table_rows(lead, NORMATIVE_FIELD_HEADER)
        type_positions = [position for position, (level, _, _) in enumerate(entries)
                          if level == 3 and parents[position] == type_position]
        if NORMATIVE_TYPE_HEADER in headers:
            if NORMATIVE_FIELD_HEADER in headers:
                errors.append(f"{path}: 类型目录的字段表须放在对应类型定义中")
            if not template_source and not type_rows:
                errors.append(f"{path}: 类型索引没有实际条目")
            indexed = []
            for row in type_rows:
                if len(row) != len(NORMATIVE_TYPE_HEADER):
                    continue
                indexed.append(row[0].strip(" `"))
                if not template_source and not MARKDOWN_LINK.search(row[4]):
                    errors.append(f"{path}: 类型“{row[0]}”缺少详细定义链接")
            defined = []
            for position in type_positions:
                title = entries[position][1]
                parts = [part.strip(" `") for part in title.split(" | ")]
                if len(parts) not in (2, 3) or not all(parts):
                    errors.append(f"{path}: 类型标题须写“分类 | 类型标识 [| 子场景]”：{title}")
                    continue
                type_id = " | ".join(parts[1:])
                defined.append(type_id)
                body = section_lead(lines, entries, position)
                item_headers = table_headers(body)
                if not template_source and not body.strip():
                    errors.append(f"{path}: 类型“{type_id}”缺少定义内容")
                if any(header != NORMATIVE_FIELD_HEADER for header in item_headers):
                    errors.append(f"{path}: 类型“{type_id}”的字段表头与模板不一致")
                if NORMATIVE_FIELD_HEADER in item_headers and not template_source and not table_rows(body, NORMATIVE_FIELD_HEADER):
                    errors.append(f"{path}: 类型“{type_id}”的字段表没有实际字段")
            if not template_source:
                for type_id, count in Counter(indexed).items():
                    if count > 1:
                        errors.append(f"{path}: 类型索引重复：{type_id}")
                for type_id, count in Counter(defined).items():
                    if count > 1:
                        errors.append(f"{path}: 类型定义重复：{type_id}")
                for type_id in sorted(set(indexed) - set(defined)):
                    errors.append(f"{path}: 类型索引“{type_id}”缺少同名定义")
                for type_id in sorted(set(defined) - set(indexed)):
                    errors.append(f"{path}: 类型定义“{type_id}”缺少同名索引")
        elif NORMATIVE_FIELD_HEADER in headers:
            if type_positions:
                errors.append(f"{path}: 仅字段规范不设置类型子章节")
            if not template_source and not field_rows:
                errors.append(f"{path}: 字段表没有实际字段")
        else:
            errors.append(f"{path}: 类型与字段规范缺少类型索引或字段表固定表头")
        if any(header not in (NORMATIVE_TYPE_HEADER, NORMATIVE_FIELD_HEADER) for header in headers):
            errors.append(f"{path}: 类型与字段规范存在模板外表头")

    body_end = next((line for level, name, line in entries if level == 2 and name in ("附录", "引用")), None)
    body = content if body_end is None else "\n".join(lines[:body_end - 1])
    if any("示例值" in header for header in table_headers(body)):
        errors.append(f"{path}: 规范正文的示例值应移至附录")
    return errors


def research_name(cell: str) -> str:
    return MARKDOWN_LINK.sub(r"\1", cell).strip(" *`")


def check_research_sources(path: str | Path, text: str, template: bool) -> list[str]:
    """Match numbered citations only. Ordinary links need no separate bibliography."""
    errors = []
    sources = {}
    previous = 0
    headers = table_headers(text)
    for header in (RESEARCH_SOURCES, RESEARCH_NUMBERED_SOURCES):
        if header not in headers:
            continue
        rows = required_rows(text, header, f"{path}: “来源清单”", errors)
        if template:
            continue
        for row in rows:
            if len(row) != len(header):
                continue
            links = {url.split("#", 1)[0] for url in WEB_URL.findall(row[-1])}
            if not links and not MARKDOWN_LINK.search(row[-1]):
                errors.append(f"{path}: 来源清单每项须提供来源链接")
            if header == RESEARCH_NUMBERED_SOURCES:
                number = row[0].strip("[]")
                if not number.isdecimal() or int(number) <= previous:
                    errors.append(f"{path}: 来源清单须按编号递增排列")
                    continue
                previous = int(number)
                sources[number] = links
    if template:
        return errors
    citations = {(number, url) for line in without_fenced_code(text)
                 for number, url in MARKDOWN_LINK.findall(INLINE_CODE.sub("", line))
                 if number.isdecimal() and (WEB_URL.match(url) or url == "#来源清单")}
    for number, url in sorted(citations):
        if number not in sources or (url != "#来源清单" and url.split("#", 1)[0] not in sources[number]):
            errors.append(f"{path}: 引用 [{number}] 与来源清单的编号或链接不符")
    return errors


def has_research_explanation(body: str) -> bool:
    """Count text in subsections and table rows. Leave the meaning of claims to review."""
    text = "\n".join(without_fenced_code(without_native_code(body)))
    text = re.sub(r"<!--.*?-->|<(code|a)\b[^>]*>.*?</\1\s*>", "", text, flags=re.S | re.I)
    headers = table_headers(text)
    for line in text.splitlines():
        if HEADING.match(line) or table_cells(line) in headers:
            continue
        visible = quality.LINK.sub("", INLINE_CODE.sub("", LIST_ITEM.sub("", line)))
        visible = re.sub(r"!?\[\[[^\]]+\]\]", "", NATIVE_MARKUP.sub("", visible))
        if re.search(r"[^\W_]", WEB_URL.sub("", visible)):
            return True
    return False


def check_research_material(path: str | Path, text: str) -> list[str]:
    """Research materials share a title and body. Only retained tables have a schema."""
    template = Path(path).name == "调研过程模板.md"
    text = without_native_code(text)
    lines = text.splitlines()
    entries = headings(text)
    if not entries or entries[0][0] != 1 or sum(level == 1 for level, _, _ in entries) != 1:
        return [f"{path}: 调研材料须以一个一级标题开篇"]
    errors = []
    projects: dict[str, set[str]] = {}
    for position, (level, name, start) in enumerate(entries):
        lead = section_lead(lines, entries, position)
        child = position + 1 < len(entries) and entries[position + 1][0] > level
        # A return link printed below a heading is navigation, not research evidence.
        body = re.sub(r"^\s*\[[^\]]+\]\((?:\./)?1-调研概述\.md(?:#[^)]*)?\)\s*$", "", lead, flags=re.M)
        if not name or (not child and not body.strip()):
            errors.append(f"{path}:{start + 1}: 调研材料的标题和正文不能为空")
        headers = table_headers(lead)
        if not headers:
            continue
        location = f"{path}:{start + 1}: “{name}”"
        if name == "来源清单" and not any(h in (RESEARCH_SOURCES, RESEARCH_NUMBERED_SOURCES) for h in headers):
            errors.append(f"{location}固定表头与模板不一致")
        for section, header in RESEARCH_TABLES.items():
            if section == name or header in headers:
                required_rows(lead, header, location, errors)
        for header in headers:
            if name in ("项目全景", "关注侧重点") and header[0] == "项目":
                rows = required_rows(lead, header, location, errors)
                names = {research_name(row[0]) for row in rows}
                if "" in names or len(names) != len(rows):
                    errors.append(f"{location}每个项目须填写一行，名称不可重复")
                projects[name] = names
            if name in RESEARCH_MATRICES:
                kind = name
            elif len(header) >= 3 and header[0] == "特性":
                kind = "特性矩阵"
            elif header[0] == "维度" and header[-1] == "取舍依据":
                kind = "差异与取舍"
            else:
                continue
            first, last = RESEARCH_MATRICES[kind]
            names = [research_name(cell) for cell in (header[1:-1] if last else header[1:])]
            if (header[0] != first or (last and header[-1] != last) or len(set(names)) < 2
                    or len(names) != len(set(names)) or not all(names)
                    or any(bool(PLACEHOLDER.fullmatch(item)) != template for item in names)):
                errors.append(f"{path}:{start + 1}: “{kind}”项目列或固定表头与模板不一致，须比较至少两个不同项目")
                continue
            required_rows(lead, header, location, errors)
            projects.setdefault(kind, set()).update(names)
    if "项目全景" in projects:
        for kind in ("特性矩阵", "关注侧重点"):
            if kind in projects and projects[kind] != projects["项目全景"]:
                errors.append(f"{path}: “{kind}”须逐一覆盖项目全景中的项目")
    scope = projects.get("项目全景", projects.get("特性矩阵"))
    if scope and not projects.get("差异与取舍", set()).issubset(scope):
        errors.append(f"{path}: “差异与取舍”包含比较范围外的项目")
    errors.extend(check_research_sources(path, text, template))
    return errors


def check_report_skeleton(content: str, path: str, template_source: bool = False) -> list[str]:
    errors: list[str] = []
    entries = headings(content)
    lines = content.splitlines()
    chapter_names = [name for level, name, _ in entries if level == 2]
    expected = ["结论", "用例结果"]
    valid = (expected,)
    if chapter_names not in valid:
        errors.append(f"{path}: 测试报告须按结论、用例结果排列，不增加补充信息章节")
    chapters = named_sections(content, 2)
    if REPORT_CASE_HEADER not in table_headers(chapters.get("用例结果", "")):
        errors.append(f"{path}: “用例结果”缺少固定表头")
    coverage_positions = []
    for position, (level, name, _) in enumerate(entries):
        if level < 3:
            continue
        if level == 3 and name == "范围外未覆盖" and ancestor(entries, position, 2) == "用例结果":
            coverage_positions.append(position)
        else:
            errors.append(f"{path}: 测试报告存在模板外子章节：{name}")
    if template_source and len(coverage_positions) != 1:
        errors.append(f"{path}: 模板须包含条件子节“范围外未覆盖”")
    if len(coverage_positions) > 1:
        errors.append(f"{path}: “范围外未覆盖”子节重复")
    for position in coverage_positions:
        coverage = section_body(lines, entries, position)
        if REPORT_COVERAGE_HEADER not in table_headers(coverage):
            errors.append(f"{path}: “范围外未覆盖”缺少固定表头")
        elif not template_source and not table_rows(coverage, REPORT_COVERAGE_HEADER):
            errors.append(f"{path}: “范围外未覆盖”缺少实际用例")
    return errors


def check_template(path: Path) -> list[str]:
    errors: list[str] = []
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if path.name in STRUCTURES:
        errors.extend(check_structure_declaration(content, path))
    first_heading_line = next((line for level, _, line in headings(content) if level == 1), None)
    is_api_scenario_guide = path.name == "API场景操作指南模板.md"
    is_api_contract = path.name == "API文档模板.md"
    is_normative_document = path.name == "规范类文档模板.md"
    is_test_report = path.name == "测试报告模板.md"
    is_ablation_report = path.name == "消融试验报告模板.md"
    is_test_plan_or_cases = path.name in {"测试方案模板.md", "测试用例表模板.md"}
    if not (is_api_contract or is_api_scenario_guide or is_normative_document or is_test_report
            or is_ablation_report or is_test_plan_or_cases) and (
        "目标与特性总览" not in content or "#目标与正文双向核对" not in content
    ):
        errors.append(f"{path}: 缺少总览组织依据或写后双向核对引用")
    if path.name == "调研过程模板.md":
        errors.extend(check_research_material(path, content))
        chapters = [name for level, name, _ in headings(content) if level == 2]
        if chapters != [rule.path[0] for rule in STRUCTURES[path.name]]:
            errors.append(f"{path}: 调研过程模板须按章序展示全部必需和可选章节")
    if is_test_report:
        errors.extend(check_report_skeleton(content, str(path), template_source=True))
        if "#目标与正文双向核对" not in content:
            errors.append(f"{path}: 缺少写后双向核对引用")
    if is_api_scenario_guide:
        top = [name for level, name, _ in headings(content) if level == 1]
        if top != ["<业务场景名称>操作指南"]:
            errors.append(f"{path}: 成品标题须为 # <业务场景名称>操作指南")
        required_sections = ("## 使用范围", "## 操作流程", "## 结果核验", "## 相关契约")
        missing_sections = [section for section in required_sections if section not in content]
        if missing_sections:
            errors.append(f"{path}: 缺少场景操作指南核心章节 {', '.join(missing_sections)}")
    if is_api_contract:
        api_entries = headings(content)
        for position, (level, name, _) in enumerate(api_entries):
            if level == 4 and ancestor(api_entries, position, 2) == "API":
                body = section_body(lines, api_entries, position)
                errors.extend(check_api_operation(name, body, str(path), standalone=True))
                errors.extend(check_api_examples(name, body, str(path)))
    if is_normative_document:
        errors.extend(check_normative_document(content, str(path), template_source=True))
        found_sections = tuple(name for level, name, _ in headings(content) if level == 2)
        if found_sections != NORMATIVE_SECTIONS:
            errors.append(f"{path}: 规范类文档模板须展示核心和条件章节")
        for header in (NORMATIVE_TYPE_HEADER, NORMATIVE_FIELD_HEADER):
            if header not in table_headers(content):
                errors.append(f"{path}: 规范类文档模板缺少固定表头：{'、'.join(header)}")
    if path.name in {"项目设计模板.md", "项目变更方案模板.md"}:
        entries = headings(content)
        if path.name == "项目设计模板.md":
            use_cases = named_sections(content, 1).get("用例", "")
            diagram = use_cases.find("<use_case_diagram>")
            table = use_cases.find("| 用例编号与名称 |")
            if "**系统用例图**" not in use_cases or diagram < 0 or table < 0 or diagram > table:
                errors.append(f"{path}: 用例章须在用例表前保留系统用例图图位")
        design_sections = {
            name: section_body(lines, entries, position)
            for position, (level, name, _) in enumerate(entries)
            if level == 2
            and (path.name == "项目设计模板.md" or ancestor(entries, position, 1) == "设计")
        }
        diff_header = ["对象", "变更类别", "变更前", "变更后", "影响与处理"]
        if path.name == "项目变更方案模板.md":
            design_chapter = named_sections(content, 1).get("设计", "")
            for name in CHANGE_DETAIL_TABLES:
                errors.extend(check_detail_table(name, design_sections.get(name, ""), str(path)))
            if KEY_DESIGN_HEADER not in table_headers(design_chapter):
                errors.append(f"{path}: 关键设计结论缺少固定表头")
        for name in ("API 设计", "表设计"):
            if diff_header not in table_headers(design_sections.get(name, "")):
                errors.append(f"{path}: {name}缺少 API／表变更差异表骨架")
        if EXTERNAL_DEPENDENCY_HEADER not in table_headers(design_sections.get("外部依赖设计", "")):
            errors.append(f"{path}: 外部依赖设计缺少固定表头")
        table_design_headers = table_headers(design_sections.get("表设计", ""))
        if TABLE_QUERY_HEADER not in table_design_headers:
            errors.append(f"{path}: 表设计缺少逐查询计划固定表头")
        table_position = next(
            (i for i, (level, name, _) in enumerate(entries)
             if level == 2 and name == "表设计"
             and (path.name == "项目设计模板.md" or ancestor(entries, i, 1) == "设计")), None
        )
        if table_position is not None and TABLE_QUERY_HEADER not in table_headers(section_lead(lines, entries, table_position)):
            errors.append(f"{path}: 逐查询计划固定表头须位于逐表规格之前")
        if path.name == "项目变更方案模板.md":
            if TABLE_INDEX_HEADER not in table_design_headers:
                errors.append(f"{path}: 表设计缺少索引清单固定表头")
    heading_lines = [line.strip() for line in lines if HEADING.match(line)]
    for heading, count in Counter(heading_lines).items():
        if count > 1:
            errors.append(f"{path}: 标题 {heading} 重复出现 {count} 次")
    in_fence = False
    last_comment = False

    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        location = f"{path}:{number}"
        if "〈" in line or "〉" in line or "【" in line or "】" in line:
            errors.append(f"{location}: 使用了旧占位符符号，变量应写成 <变量名>")
        if stripped.startswith("```"):
            in_fence = not in_fence
            last_comment = False
            continue
        if in_fence or not stripped:
            continue
        if line.lstrip().startswith(">"):
            if first_heading_line is not None and number - 1 > first_heading_line and stripped.startswith("> 模板说明："):
                errors.append(f"{location}: 模板说明须集中在首个一级标题之前或配套指南")
            if not re.match(r"^\s*>\s*模板说明：", line) and not last_comment:
                errors.append(f"{location}: 说明块应以 > 模板说明： 开始")
            last_comment = True
            continue
        for placeholder in PLACEHOLDER.findall(line):
            if len(placeholder) > 24:
                errors.append(f"{location}: <{placeholder}> 过长；解释填写要求应放入相邻说明块")
        last_comment = False

        if (
            HEADING.match(line)
            or line.lstrip().startswith("|")
            or re.fullmatch(r"\s*(?:---+|\*\*\*+|___+)\s*", line)
            or STRUCTURAL_LABEL.match(line)
            or re.fullmatch(r"\s*<[^<>\n]+>\s*", line)
        ):
            continue
        if LIST_ITEM.match(line):
            errors.append(f"{location}: 列表用于模板说明时须放入 > 模板说明： 块中")
        else:
            errors.append(f"{location}: 无法判断是成品结构还是说明；成品结构保留在正文，说明改为 > 模板说明：")

    errors.extend(table_errors(content, str(path)))
    if in_fence:
        errors.append(f"{path}: 代码围栏未闭合")
    return errors


def structure_nodes(content: str) -> tuple[list[str], list[tuple[int, str, int]], list[int | None]]:
    """Retain parent identity, so repeated entries cannot borrow another entry's data."""
    lines = content.splitlines()
    entries = headings(without_native_code(content))
    parents: list[int | None] = []
    stack: list[int] = []
    for pos, (level, _, _) in enumerate(entries):
        while stack and entries[stack[-1]][0] >= level:
            stack.pop()
        parents.append(stack[-1] if stack else None)
        stack.append(pos)
    return lines, entries, parents


def structure_name_matches(pattern: str, name: str) -> bool:
    return pattern == "*" or (bool(re.fullmatch(pattern[3:], name)) if pattern.startswith("re:") else pattern == name)


def structure_positions(entries, parents, pattern: tuple[str, ...], base: int, root: int | None = None) -> list[int]:
    result = []
    for pos, (level, _, _) in enumerate(entries):
        if level != base + len(pattern) - 1:
            continue
        current: int | None = pos
        for part in reversed(pattern):
            if current is None or not structure_name_matches(part, entries[current][1]):
                break
            current = parents[current]
        else:
            if root is not None:
                ancestor_pos = pos
                while entries[ancestor_pos][0] > base and parents[ancestor_pos] is not None:
                    ancestor_pos = parents[ancestor_pos]
                if ancestor_pos != root:
                    continue
            result.append(pos)
    return result


def structure_base(entries, rules: tuple[Section, ...]) -> int:
    patterns = {rule.path[0] for rule in rules if rule.path[0] != "*"}
    fixed_levels = [level for level, name, _ in entries if name in patterns]
    if fixed_levels:
        return min(fixed_levels)
    return min((level for level, name, _ in entries if any(structure_name_matches(p, name) for p in patterns)), default=1)


def structure_heading_path(entries, parents, position: int, base: int) -> tuple[str, ...]:
    path = []
    current: int | None = position
    while current is not None and entries[current][0] >= base:
        path.append(entries[current][1])
        current = parents[current]
    return tuple(reversed(path))


def template_heading_matches(pattern: str, name: str) -> bool:
    """Match a source heading, including fillable names and conditional notes."""
    if pattern == "*" or pattern.startswith("re:"):
        return structure_name_matches(pattern, name)
    pattern = re.sub(r"（(?:仅|按需)[^）]*）$", "", pattern)
    pieces = re.split(r"(<[^<>]+>)", pattern)
    expression = "".join(r".+?" if piece.startswith("<") else re.escape(piece) for piece in pieces)
    if pattern.startswith("示例 1："):
        expression = expression.replace(re.escape("示例 1："), r"示例 [1-9]\d*：", 1)
    return bool(re.fullmatch(expression, name))


def check_template_heading_scope(
    entries, parents, source_entries, source_parents, base: int, source_base: int,
    roots: list[int | None], template_name: str, label: str, delegated: tuple[int, ...] = (),
) -> list[str]:
    """Reject chapters absent from the chosen skeleton, including nested extras."""
    allowed = [structure_heading_path(source_entries, source_parents, pos, source_base)
               for pos, (level, _, _) in enumerate(source_entries) if level >= source_base]
    allowed.extend(rule.path for rule in STRUCTURES[template_name])
    errors: list[str] = []
    if template_name not in FLEXIBLE_HEADING_TEMPLATES and base > 1:
        titles = [(level, name, line) for level, name, line in entries if level < base]
        if len(titles) != 1 or titles[0][0] != base - 1:
            errors.append(f"{label}: 模板要求一个一级文档标题，当前有 {len(titles)} 个")
    for root in roots:
        if root is not None:
            base = entries[root][0]
        for pos, (level, name, line) in enumerate(entries):
            if level < base:
                continue
            if template_name in {"调研过程模板.md", "实验报告模板.md"} and level > base:
                # Research methods and observed results can need case-specific subsections.
                continue
            # A parent owns the target heading, its child template owns the descendants.
            current: int | None = pos
            while current is not None and current != root:
                current = parents[current]
                if current in delegated:
                    break
            if current != root:
                continue
            path = structure_heading_path(entries, parents, pos, base)
            if level != base + len(path) - 1 or not any(
                len(pattern) == len(path) and all(template_heading_matches(a, b) for a, b in zip(pattern, path))
                for pattern in allowed
            ):
                errors.append(f"{label}:{line + 1}: 模板外章节：{' / '.join(path)}")
    return errors


def structure_label_errors(body: str, labels: tuple[str, ...], location: str) -> list[str]:
    # Preserve code and native diagrams as content; split at every label so a later
    # optional label cannot make an empty required field appear filled.
    markers = list(re.finditer(r"(?m)^\s*\*\*([^*\n]+)\*\*\s*[:：]?", body))
    blocks = {match[1]: body[match.end():markers[i + 1].start() if i + 1 < len(markers) else len(body)].strip()
              for i, match in enumerate(markers)}
    if blocks.get("设计目的", "").startswith(("|", "```", "~~~", "#")):
        blocks["设计目的"] = ""
    if "系统用例图" in blocks:
        blocks["系统用例图"] = re.split(r"(?m)^\s*\|", blocks["系统用例图"], maxsplit=1)[0].strip()
    return [f"{location}: 缺少或未填写固定说明项“{label}”" for label in labels if not blocks.get(label)]


def structure_header_matches(expected: list[str], actual: list[str]) -> bool:
    if "<factor_columns>" not in expected:
        return expected == actual
    start = expected.index("<factor_columns>")
    after = len(expected) - start - 1
    end = len(actual) - after
    columns = actual[start:end]
    return (actual[:start] == expected[:start] and actual[end:] == expected[start + 1:]
            and bool(columns) and all(columns) and len(set(actual)) == len(actual))


def experiment_result_errors(content: str, header: list[str], location: str) -> list[str]:
    """Check every group separately. A filled first table must not hide an empty later table."""
    lines = without_fenced_code(content)
    errors = []
    for index, line in enumerate(lines[:-1]):
        if table_cells(line) != header:
            continue
        divider = table_cells(lines[index + 1])
        if not divider or not all(TABLE_SEPARATOR.fullmatch(cell) for cell in divider):
            continue
        if index + 2 >= len(lines) or table_cells(lines[index + 2]) is None:
            errors.append(f"{location}: 每张实验结果表都须有记录")
    for row in table_rows(content, header):
        if len(row) != len(header):
            continue  # 普通表格检查会报告列数
        item, _, observed, verdict, evidence = row
        if "未执行" in verdict:
            if observed in {"未执行", "无", "—", "-"} and evidence in {"未执行", "无", "—", "-"}:
                errors.append(f"{location}: {item} 未执行时须交代原因或替代依据")
            continue
        # 允许有定位信息的历史摘要或表内原始数据，避免把缺失档案伪造成链接。
        plain = re.sub(r"[`*。\s]", "", evidence)
        if plain in {"", "-", "—", "无", "同上", "通过", "符合", "正常", "成功", "失败",
                     "不通过", "未通过", "已验证", "见上", "未执行"} or evidence == verdict:
            errors.append(f"{location}: {item} 证据须指向原始观察或可定位的记录，不能只写判定")
    return errors

def structure_table_errors(body: str, source_body: str, rule: Section, location: str) -> list[str]:
    expected = table_headers(source_body)
    actual = table_headers(body)
    required = [header[0] for header in expected] if rule.tables is None else rule.tables
    errors = []
    for key in required:
        header = next((item for item in expected if item[0] == key), None)
        if header is None:
            errors.append(f"{location}: 结构声明引用了模板中不存在的表：{key}")
            continue
        alternatives = [header]
        if rule.omit_columns:
            alternatives.append([cell for cell in header if cell not in rule.omit_columns])
        if not any(structure_header_matches(option, item) for option in alternatives for item in actual):
            errors.append(f"{location}: 缺少固定表头：{'、'.join(header)}")
    # Optional tables may be removed, but retained tables keep their fixed columns.
    for header in actual:
        candidates = [item for item in expected if item[0] == header[0]]
        if not candidates and not rule.additional_tables:
            errors.append(f"{location}: 保留表格须使用模板固定表头，未识别“{header[0]}”")
        if candidates and not any(
            structure_header_matches([cell for cell in item if cell not in rule.omit_columns], header)
            or structure_header_matches(item, header) for item in candidates
        ):
            errors.append(f"{location}: 固定表头“{header[0]}”列名或顺序不符合模板")
    return errors


def check_structure_declaration(content: str, path: Path) -> list[str]:
    """Fail the template gate when a maintained path/selector drifts out of sync."""
    rules = STRUCTURES[path.name]
    lines, entries, parents = structure_nodes(content)
    base = entries[0][0] if path.name == "API接入手册模板.md" and entries else structure_base(entries, rules)
    errors = []
    for rule in rules:
        matches = structure_positions(entries, parents, rule.path, base)
        if len(matches) != 1:
            errors.append(f"{path}: 结构声明须唯一定位模板章节：{' / '.join(rule.path)}")
            continue
        source_body = section_lead(lines, entries, matches[0])
        headers = table_headers(source_body)
        if rule.tables is None and not headers:
            errors.append(f"{path}: 结构声明要求固定表头，模板章节却没有表格：{' / '.join(rule.path)}")
        errors.extend(structure_table_errors(source_body, source_body, rule, str(path)))
        for name in rule.labels:
            if f"**{name}**" not in source_body:
                errors.append(f"{path}: 结构声明的固定说明项不存在：{name}")
    return errors


def check_release_rows(rows: list[list[str]], location: str) -> list[str]:
    if not rows:
        return [f"{location}: 请填写正式发布记录，或删除空表并写明发布状态（尚未发布或待核实）"]
    seen = set()
    previous = date.max
    errors = []
    for row in rows:
        if len(row) != 4 or not all(row):
            errors.append(f"{location}: 每个正式版本须填写全部四列")
            continue
        version, published, _, note = row
        version = version.strip("`")
        if not RELEASE_VERSION.fullmatch(version) or version in seen:
            errors.append(f"{location}: 正式版本须为唯一的三段式版本号，发现 {version}")
        seen.add(version)
        try:
            day = date.fromisoformat(published)
            if day.isoformat() != published or day > previous:
                raise ValueError
            previous = day
        except ValueError:
            errors.append(f"{location}: 发布日期须按 YYYY-MM-DD 从新到旧排列，发现 {published}")
        if f"release/{version}.md" not in local_targets(note):
            errors.append(f"{location}: {version} 须链接对应的 release/{version}.md")
    return errors


def integration_targets(lines, entries, parents, candidates) -> tuple[int, ...]:
    """Recognize a partial workflow even when either scope or steps are missing."""
    children = {r.path[1] for r in STRUCTURES["API接入手册模板.md"] if len(r.path) == 2}
    targets = {parent for pos, parent in enumerate(parents)
               if any(structure_name_matches(name, entries[pos][1]) for name in children)}
    return tuple(pos for pos in candidates if pos in targets or any(
        header[0] == "接入方" for header in table_headers(section_lead(lines, entries, pos))))


def has_report_entry(lead: str) -> bool:
    """Read the entire summary field, stopping before separate evidence lists."""
    fields = label_blocks(without_native_code(lead), ("汇总报告",))
    if not fields:
        return False
    lines = []
    for line in fields[0][1].splitlines():
        item = LIST_ITEM.sub("", line).strip().replace("**", "")
        if re.match(r"(?:生成条件|预定路径|报告路径|路径|报告链接|附件)[：:]", item):
            lines.append(item)
            continue
        if (LIST_ITEM.match(line) or STRUCTURAL_LABEL.match(line)
                or re.match(r"\[?(?:示例|(?:上一轮|旧版|历史)(?:历史)?(?:报告|证据))", item)):
            break
        lines.append(line)
    report = re.sub(r"<code\b[^>]*>.*?</code>", "", "\n".join(lines), flags=re.S | re.I)
    visible = INLINE_CODE.sub("code", report)
    if (MARKDOWN_LINK.search(visible) or re.search(r'<a\b[^>]*\bhref="[^"]+"[^>]*>.+?</a>', visible, re.S)
            or re.search(r'<figure\b[^>]*>\s*<source\b[^>]*\btoken="[^"]+"[^>]*/>\s*</figure>', visible)):
        return True
    path = re.search(r"(?:^|[\s：:为于])[^\s`<>\[\]()]+\.html?\b", visible, re.I)
    quoted_path = any(re.fullmatch(r"[^\n`<>\[\]]+\.html?", m[0].strip("` "), re.I)
                      for m in INLINE_CODE.finditer(report))
    condition = re.search(r"生成条件[：:]\s*\S|(?:首轮|执行|运行|测试|验收|回归|验证).{0,16}(?:后|时|结束|完成|通过)", visible)
    return bool((path or quoted_path) and condition)


def check_declared_structure(content: str, label: str, template_name: str, *,
                             fragment_roots: tuple[int, ...] | None = None) -> list[str]:
    rules = STRUCTURES[template_name]
    source_path = next(SKILL_ROOT / "references" / name for name in TEMPLATES if Path(name).name == template_name)
    source_lines, source_entries, source_parents = structure_nodes(source_path.read_text(encoding="utf-8"))
    lines, entries, parents = structure_nodes(content)
    source_base = source_entries[0][0] if template_name == "API接入手册模板.md" else structure_base(source_entries, rules)
    roots: list[int | None] = [None]
    delegated = ()
    errors = []
    if template_name == "API接入手册模板.md":
        roots = list(fragment_roots or integration_targets(lines, entries, parents, range(len(entries))))
        if not roots:
            return [f"{label}: 未找到接入目标片段；须保留设计目的、适用信息与交互流程与步骤"]
    elif template_name == "API文档模板.md":
        candidates = structure_positions(entries, parents, ("使用方法", "*"), structure_base(entries, rules))
        delegated = integration_targets(lines, entries, parents, candidates)
        if delegated:
            errors.extend(check_declared_structure(content, label, "API接入手册模板.md", fragment_roots=delegated))
    for root in roots:
        base = entries[root][0] if root is not None else structure_base(entries, rules)
        for rule in rules:
            source_matches = structure_positions(source_entries, source_parents, rule.path, source_base)
            if not source_matches:
                errors.append(f"{source_path}: 结构声明的章节不存在：{' / '.join(rule.path)}")
                continue
            source_body = section_lead(source_lines, source_entries, source_matches[0])
            matches = structure_positions(entries, parents, rule.path, base, root)
            parent_matches = structure_positions(entries, parents, rule.path[:-1], base, root) if len(rule.path) > 1 else [None]
            if rule.required:
                for parent in parent_matches:
                    found = matches if parent is None else [pos for pos in matches if parents[pos] == parent]
                    if not found:
                        context = entries[parent][1] if parent is not None else template_name
                        errors.append(f"{label}: {context}缺少必需章节：{rule.path[-1]}")
            for pos in matches:
                location = f"{label}:{entries[pos][2] + 1} ({entries[pos][1]})"
                body = section_body(lines, entries, pos)
                lead = section_lead(lines, entries, pos)
                if template_name == "调研过程模板.md" and rule.path[0] in {"研究问题与范围", "领域概念与相关工作"}:
                    if not has_research_explanation(body):
                        errors.append(f"{location}: 必需章节没有正文，须在本节或子节说明研究内容")
                elif rule.required and not re.sub(r"(?m)^\s*#+\s+.*$", "", body).strip():
                    errors.append(f"{location}: 必需章节没有正文")
                errors.extend(structure_label_errors(lead, rule.labels, location))
                grouped = template_name == "实验报告模板.md" and rule.path == ("实验结果",)
                table_scope = body if grouped else lead
                errors.extend(structure_table_errors(table_scope, source_body, rule, location))
                if rule.tables is None and (template_name in {"专题设计模板.md", "调研概述模板.md", "调研过程模板.md", "实验报告模板.md", *ITERATION_TEMPLATES}
                                            or rule.path == ("系统边界与关键流程", "代码导航")):
                    header = table_headers(source_body)[0]
                    rows = table_rows(table_scope, header)
                    if grouped:
                        errors.extend(experiment_result_errors(table_scope, header, location))
                    if not rows or any(len(row) != len(header) or not all(row) for row in rows):
                        errors.append(f"{location}: 须填写至少一条完整记录，每列均须有内容")
                if template_name == "版本历史模板.md" and rule.path == ("正式发布",) and table_headers(lead):
                    errors.extend(check_release_rows(table_rows(lead, table_headers(source_body)[0]), location))
                if template_name == "API文档模板.md" and rule.path == ("API", "*", "*"):
                    errors.extend(check_api_operation(entries[pos][1], body, location, standalone=True))
                    errors.extend(check_api_examples(entries[pos][1], body, location))
                if template_name == "测试方案模板.md" and rule.path == ("附录：测试报告",):
                    if not has_report_entry(lead):
                        errors.append(f"{location}: 汇总报告须给成品链接或附件，未执行时须给预定路径与生成条件")
                if template_name == "项目设计模板.md":
                    if rule.path == ("关键交互", "外部依赖设计"):
                        # Existing dependency checker uses relative heading levels.
                        relative = re.sub(r"(?m)^(#{1,6})(?= )", lambda m: "#" * (len(m[1]) - base + 1), body)
                        errors.extend(check_external_dependencies(relative, location))
    if template_name == "测试用例表模板.md":
        if any(name == "执行记录" for _, name, _ in entries):
            errors.append(f"{label}: 用例表只维护输入与预期，执行记录归独立测试报告")
        headers = table_headers("\n".join(source_lines))
        if len(headers) == 2:
            cases, modules = (table_rows(content, header) for header in headers)
            ids = [row[0] for row in cases if row]
            if not ids or not all(ids) or len(ids) != len(set(ids)):
                errors.append(f"{label}: 用例 ID 须非空且唯一")
            if any(len(row) != len(headers[1]) or not all(row) for row in modules):
                errors.append(f"{label}: 分模块预期每行均须填写用例 ID、模块、预期行为和核对依据")
            bindings = {(row[0], row[1]) for row in modules if len(row) >= 2}
            if len(bindings) != len(modules) or {key for key, _ in bindings} != set(ids):
                errors.append(f"{label}: 分模块预期须覆盖且仅覆盖用例表中的 ID，同一用例的模块不能重复")
    if template_name in ORDERED_TEMPLATES:
        base = structure_base(entries, rules)
        if template_name != "消融试验报告模板.md" and base != source_base:
            errors.append(f"{label}: {template_name} 的正文标题层级与模板不一致")
        chapters = [name for level, name, _ in entries if level == base]
        expected = tuple(rule.path[0] for rule in rules if rule.required or rule.path[0] in chapters)
        actual = tuple(name for name in chapters if name in expected)
        if actual != expected:
            errors.append(f"{label}: 章序应为{'、'.join(expected)}")
    errors.extend(check_template_heading_scope(entries, parents, source_entries, source_parents,
                                                structure_base(entries, rules) if roots == [None] else entries[roots[0]][0],
                                                source_base, roots, template_name, label, delegated))
    return errors


def message_map_paths(body: str, label: str) -> tuple[set[tuple[str, ...]] | None, list[str]]:
    """Read the template's indented Mermaid tree, including inline whiteboards."""
    source = re.search(r"(?m)^[ \t]*mindmap[ \t]*$", body)
    if not source:
        # Remote native nodes must be read back in their original editor.
        if re.search(r'<whiteboard\b[^>]*\b(?:token|path|id)="[^"]+"', body):
            return None, []
        return set(), [f"{label}: 消息类型导图缺少 mindmap 或可回读的画板"]

    errors = []
    paths = set()
    stack: list[tuple[int, str]] = []
    for line in body[source.end():].expandtabs().splitlines():
        node = line.strip()
        if node.startswith(("```", "~~~", "</whiteboard", "</code", "</pre")):
            break
        if not node or node.startswith(("%%", "::")):
            continue
        indent = len(line) - len(line.lstrip())
        if stack and indent <= stack[0][0]:
            break
        if len(stack) in (2, 3) and indent <= stack[-1][0]:
            errors.append(f"{label}: 消息类型导图分支 {stack[-1][1]} 缺少场景或具体 type")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        # Mermaid also permits a node id followed by a shaped display label.
        shaped = re.fullmatch(r"[\w-]*(?:\(\((.+)\)\)|\[(.+)\]|\((.+)\))", node)
        if shaped:
            node = next(part for part in shaped.groups() if part)
        node = node.strip(' "`')
        if len(stack) == 1:
            node = re.sub(r"\s*→\s*", "→", node)
        stack.append((indent, node))
        if len(stack) == 4:
            path = tuple(name for _, name in stack[1:])
            if path in paths:
                errors.append(f"{label}: 消息类型导图重复路径 {' / '.join(path)}")
            paths.add(path)
        elif len(stack) > 4:
            errors.append(f"{label}: 消息类型导图须以具体 type 为叶节点，发现多余层级 {node}")
    if len(stack) in (2, 3):
        errors.append(f"{label}: 消息类型导图分支 {stack[-1][1]} 缺少场景或具体 type")
    return paths, errors


def check_message_contract(content: str, label: str, message_types: dict[int, object]) -> list[str]:
    """Compare exact direction/scenario/type paths and the envelope of each example."""
    lines, entries, parents = structure_nodes(content)
    base = structure_base(entries, STRUCTURES["消息协议模板.md"])
    errors = []
    declared = set()
    kinds = set()
    by_heading = {}
    for pos in structure_positions(entries, parents, ("re:.+→.+", "*", "*"), base):
        direction, scene, title = structure_heading_path(entries, parents, pos, base)
        kind = re.split(r"\s+—\s+", title, maxsplit=1)[0].strip(" `")
        if kind in kinds:
            errors.append(f"{label}:{entries[pos][2] + 1}: 消息类型 {kind} 重复定义")
        kinds.add(kind)
        by_heading[pos] = kind
        declared.add((re.sub(r"\s*→\s*", "→", direction), scene, kind))

    for pos in structure_positions(entries, parents, ("消息类型导图",), base):
        mapped, issues = message_map_paths(section_body(lines, entries, pos), label)
        errors.extend(issues)
        if mapped is not None:
            for path in sorted(mapped ^ declared):
                missing = "正文" if path in mapped else "导图"
                errors.append(f"{label}: 消息类型{missing}缺少 {' / '.join(path)}")

    starts = [line for _, _, line in entries]
    for line, value in message_types.items():
        owner = bisect_left(starts, line - 1) - 1
        kind = by_heading.get(owner)
        if (not isinstance(value, (str, int)) or isinstance(value, bool)
                or not str(value).strip() or PLACEHOLDER.fullmatch(str(value).strip())):
            errors.append(f"{label}:{line}: 报文示例须填写具体 type")
        elif kind is not None and str(value) != kind:
            errors.append(f"{label}:{line}: 报文示例的 type 与正文 {kind} 不一致")
        elif (owner >= 0 and str(value) not in kinds
              and "附录：复杂消息完整示例" in structure_heading_path(entries, parents, owner, base)):
            errors.append(f"{label}:{line}: 附录报文的 type 在正文中未定义")
    return errors


def iteration_title(content: str) -> str:
    """The dated folder may omit spaces around Latin product names."""
    titles = [name for level, name, _ in headings(content) if level == 1]
    return re.sub(r"\s+", "", titles[0]) if len(titles) == 1 else ""


def check_iteration_title(content: str, label: str) -> list[str]:
    """Catch obvious stage names. Review the common outcome of the changes by hand."""
    title = iteration_title(content).rsplit("·", 1)[0]
    if not title:
        return [f"{label}: 迭代文档须有一个一级标题，写出本次交付或修复的事项"]
    generic = re.fullmatch(
        r"(?:第?[一二三四五六七八九十百\d]+[次轮期版]?|本轮|本次|首轮|首次)?"
        r"(?:迭代|迭代记录|开发|设计|评审|联调|测试|验收|验证|复测|复验|上线|发布|回归测试)"
        r"|(?:Web端?|移动端|客户端|服务端|前端|后端|页面|界面)?(?:功能|功能更新|功能优化|功能完善|功能补全|功能与视觉|更新|优化)"
        r"|v?\d+(?:\.\d+){0,2}(?:版|发布)?",
        title, re.IGNORECASE,
    )
    # “支持在线验收” can be a feature. A test run such as “浏览器复验” is evidence.
    stage = re.search(r"(?:联调|复测|复验|回归测试|验收|提测)(?:记录|报告)?$", title)
    capability = re.search(r"支持|新增|增加|允许|提供|自动触发|一键", title)
    record_action = title.endswith(("记录", "报告")) and re.search(
        r"导出|查询|生成|查看|下载|分享|保存|管理", title
    )
    if generic or (stage and not (capability or record_action)):
        return [f"{label}: 请用一个具体功能或改动结果命名迭代，将联调、验收和复测归入该功能的材料"]
    return []


def change_body(content: str) -> str:
    """A vault gives an iteration plan its own H1. Normalize only real headings."""
    entries = headings(content)
    titles = [title for level, title, _ in entries if level == 1]
    if len(titles) != 1 or not titles[0].endswith("技术方案"):
        return content
    lines = content.splitlines()
    for level, _, index in entries:
        lines[index] = lines[index].replace("#", "", 1) if level > 1 else ""
    return "\n".join(lines)


def check_document(
    content: str, label: str, template: Path | None = None, document_urls: tuple[str, ...] = ()
) -> list[str]:
    errors: list[str] = []
    message_types = {} if template and template.name == "消息协议模板.md" else None
    errors.extend(strict_json_errors(content, label, message_types=message_types))
    if message_types is not None:
        errors.extend(check_message_contract(content, label, message_types))
    for number, line in enumerate(without_fenced_code(without_native_code(content)), start=1):
        if re.fullmatch(r"<title>[^<>]*</title>", line.strip()):
            continue
        if line.startswith("<fragment ") or line == "</fragment>":
            continue
        line = re.sub(r"<https?://[^>\s]+>", "", INLINE_CODE.sub("", line))
        if "模板说明：" in line and line.lstrip().startswith(">"):
            errors.append(f"{label}:{number}: 成品遗留模板说明块")
        if PLACEHOLDER.search(NATIVE_MARKUP.sub("", line)):
            errors.append(f"{label}:{number}: 成品遗留 <变量名> 占位符")
        if any(mark in line for mark in ("〈", "〉", "【", "】")):
            errors.append(f"{label}:{number}: 成品遗留旧式模板标记")
    errors.extend(table_errors(content, label))
    if template is not None:
        if template.name == "调研概述模板.md":
            entries = headings(content)
            if entries and entries[0][0] == 1:
                lead = section_lead(without_fenced_code(content), entries, 0)
                if not quality.LINK.sub("", lead).strip(" \t\n·|"):
                    errors.append(f"{label}: 调研概述开头缺少正文，请交代研究对象、问题和关键发现")
                # Flag explicit directions to the reader, not mentions of product suggestions.
                elif re.match(r"(?:我们|本文)?建议(?:先?从[^。！？\n]*(?:开始|入手|读起|做起)|先(?:读|看|学|做|试))",
                              lead.lstrip(" \t\n*_")):
                    errors.append(f"{label}: 调研概述以行动建议开篇，请直接报告研究问题和发现，阅读顺序归索引")
        if template.name in RESEARCH_BACKLINKS:
            links = local_targets(without_native_code(content))
            for target in RESEARCH_BACKLINKS[template.name]:
                if target not in links:
                    errors.append(f"{label}: 缺少同目录的 {target} 回链")
        if template.name in ITERATION_TEMPLATES:
            errors.extend(check_iteration_title(content, label))
        if template.name == "项目变更方案模板.md":
            errors.extend(check_project_change_document(change_body(content), label, document_urls))
        elif template.name == "规范类文档模板.md":
            errors.extend(check_normative_document(content, label))
        elif template.name == "调研过程模板.md":
            errors.extend(check_research_material(label, content))
            errors.extend(check_declared_structure(content, label, template.name))
        elif template.name == "测试报告模板.md":
            errors.extend(check_report_skeleton(content, label))
        elif template.name in STRUCTURES:
            errors.extend(check_declared_structure(content, label, template.name))
        else:
            errors.append(f"{label}: 暂无 {template.name} 的自动结构检查；须逐项人工核对")
    return errors


def ordered_targets(content: str) -> list[str]:
    """Keep link order and repeated destinations, excluding code and anchors."""
    return [unquote(url.split("#", 1)[0]).removeprefix("./")
            for url in quality.targets(content, navigation=True)]


def local_targets(content: str) -> set[str]:
    return set(ordered_targets(content))


DESIGN_TEMPLATES = {
    "接口契约": "API文档模板.md",
    "接入手册": "API接入手册模板.md",
    "规范": "规范类文档模板.md",
    "场景操作指南": "API场景操作指南模板.md",
    "消息协议": "消息协议模板.md",
}


def dated_topic(name: str) -> bool:
    match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})-(\S.*)", name)
    if not match:
        return False
    try:
        date.fromisoformat(match[1])
    except ValueError:
        return False
    return True


def check_design_pages(root: Path, index_links: set[str]) -> list[str]:
    errors = []
    folder = root / "B-重要设计"
    numbers = set()
    pages = sorted(folder.rglob("*.md"))
    if pages and not (folder / "B1-项目设计.md").is_file():
        errors.append("B-重要设计: 缺少 B1-项目设计.md")
    for path in pages:
        location = path.relative_to(root).as_posix()
        match = re.fullmatch(r"B([1-9][0-9]*)-(\S.*)", path.stem)
        if path.parent != folder or not match:
            errors.append(f"{location}: 设计文档须平铺在 B-重要设计，按 B序号-具体主题.md 命名")
            continue
        number, topic = match.groups()
        if number in numbers:
            errors.append(f"{location}: 设计编号 B{number} 重复")
        numbers.add(number)
        if number == "1" or topic == "项目设计":
            if path.name != "B1-项目设计.md":
                errors.append(f"{location}: 项目设计固定为 B1-项目设计.md")
            template = "项目设计模板.md"
        else:
            kind, separator, scope = topic.partition("-")
            if kind in DESIGN_TEMPLATES and (separator or kind in {"接入手册", "场景操作指南", "规范"}) and not scope.strip():
                errors.append(f"{location}: 请补充目标、场景、规范主题或契约范围")
            template = DESIGN_TEMPLATES.get(kind, "专题设计模板.md")
            if topic in {"离线缓存", "Web界面交互", "Web 界面交互", "定时任务", "消息队列", "重试机制"}:
                errors.append(f"{location}: 设计标题请写可观察的目标，如“断网时仍能打开页面”")
        if location not in index_links:
            errors.append(f"0-索引.md: 未链接 {location}")
        errors.extend(check_document(path.read_text(encoding="utf-8"), location, Path(template)))
    return errors


def check_research_folder(root: Path, folder: Path, index_links: set[str]) -> list[str]:
    errors = []
    location = folder.relative_to(root).as_posix()
    if not dated_topic(folder.name):
        return [f"{location}: 目录名须为 YYYY-MM-DD-主题，日期须有效"]
    docs = RESEARCH_PAGES
    entry = docs[0]
    if f"{location}/{entry}" not in index_links:
        errors.append(f"0-索引.md: 未链接 {location}/{entry}")
    if not (folder / "reference").is_dir():
        errors.append(f"{location}: 缺少保存参考文献的 reference/ 目录")
    for path in folder.iterdir():
        if path.name not in (*docs, "reference") and not path.name.startswith("."):
            errors.append(f"{location}/{path.name}: 调研正文固定三篇，原始材料放入 reference/")
    for name in docs:
        path = folder / name
        label = f"{location}/{name}"
        if not path.is_file():
            errors.append(f"{location}: 缺少 {name}")
            continue
        body = path.read_text(encoding="utf-8")
        errors.extend(check_document(body, label, Path(path.stem[2:] + "模板.md")))
        if name != entry:
            continue
        index = named_sections(body, 2).get("材料索引", "")
        destinations = [link for row in table_rows(index, ["材料", "解决的问题"]) if row
                        for link in ordered_targets(row[0])]
        if [link for link in destinations if link in docs] != list(docs[1:]):
            errors.append(f"{label}: 材料索引须依次链接调研过程和实验报告")
        ref = (folder / "reference").resolve()
        if not any(link.startswith("reference/") and (folder / link).resolve().is_relative_to(ref)
                   and (folder / link).is_file() for link in destinations):
            errors.append(f"{label}: 请链接本项 reference/ 中的参考资料")
    return errors


def read_html_document(source: str, label: str, *, iteration: bool) -> tuple[str, list[str]]:
    """Validate the same HTML structure for individual files and project deliveries."""
    body, report = quality.html_body(source, iteration=iteration)
    errors = []
    if not report.main:
        errors.append(f"{label}: 报告正文须放在 main 内")
    if iteration:
        errors.extend(f"{label}:{error}" for error in report.errors)
        sections = [rule.path[0] for rule in STRUCTURES[STAGE_TEMPLATES["测试报告"]]]
        if report.headings != [("h1", "top"), *(("h2", name) for name in sections)]:
            errors.append(f"{label}: h1 的 id 须为 top，h2 的 id 须依次为{'、'.join(sections)}")
    return body, errors


def check_iteration_folder(root: Path, folder: Path, index_links: set[str]) -> list[str]:
    """Validate one delivery. Auxiliary evidence stays outside the numbered flow."""
    location = folder.relative_to(root).as_posix()
    kind, _, topic = folder.name[11:].partition("-")
    if not dated_topic(folder.name) or kind not in ITERATION_STAGES or not topic.strip():
        return [f"{location}: 请在 D-迭代 下平铺 YYYY-MM-DD-feature-主题 或 YYYY-MM-DD-hotfix-主题，日期须有效"]

    errors = []
    stages = ITERATION_STAGES[kind]
    files = {f"{i}-{stage}" + (".html" if stage == "测试报告" else ".md"): stage
             for i, stage in enumerate(stages, 1)}
    entry, *rest = files
    for destination in (entry, rest[-1]):
        if f"{location}/{destination}" not in index_links:
            errors.append(f"0-索引.md: 未链接 {location}/{destination}")
    if not (folder / "reference").is_dir():
        errors.append(f"{location}: 缺少本事项的 reference/ 目录")
    for path in sorted(folder.iterdir()):
        if path.name not in files and path.name != "reference" and not path.name.startswith("."):
            errors.append(f"{location}/{path.name}: {kind} 主目录只放规定的流程正文，附件归入 reference/")

    for name, stage in files.items():
        path = folder / name
        label = f"{location}/{name}"
        if not path.is_file():
            errors.append(f"{label}: 缺少 {kind} 的{stage}")
            continue
        content = path.read_text(encoding="utf-8")
        if stage == "测试报告":
            content, issues = read_html_document(content, label, iteration=True)
            errors.extend(issues)
        expected = f"{topic} · {stage}"
        if iteration_title(content) != re.sub(r"\s+", "", expected):
            errors.append(f"{label}: 标题应为“{expected}”，主题须与目录一致，可省略空格")
        errors.extend(check_document(content, label, Path(STAGE_TEMPLATES[stage])))
        links = local_targets(content)
        if name == entry:
            nav = named_sections(content, 2).get("交付导航", "")
            steps = [
                target
                for row in table_rows(nav, ["文档", "解决的问题"]) if row
                for target in ordered_targets(row[0]) if target in files
            ]
            if steps != rest:
                errors.append(f"{label}: 交付导航须按顺序各链接一次 {'、'.join(rest)}")
        elif entry not in links:
            errors.append(f"{label}: 缺少事项入口 {entry} 回链")
        if stage == "测试方案":
            appendix = named_sections(content, 2).get("附录：测试报告", "")
            if rest[-1] not in local_targets(appendix):
                errors.append(f"{label}: 测试报告附录须链接 {rest[-1]}")
        if stage == "测试报告" and rest[-2] not in links:
            errors.append(f"{label}: 须链接对应的 {rest[-2]}")
    return errors


def check_project_sections(root: Path, index_links: set[str]) -> list[str]:
    """A project can start with A alone. Each C/D directory has its own entry."""
    errors = check_design_pages(root, index_links)
    for section, check in (("C-调研", check_research_folder), ("D-迭代", check_iteration_folder)):
        folder = root / section
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if path.name.startswith("."):
                continue
            if path.is_dir():
                errors.extend(check(root, path, index_links))
            elif section == "D-迭代" or path.suffix == ".md":
                errors.append(f"{path.relative_to(root)}: 请为每个事项建立独立目录")
    return errors


def check_library_links(root: Path) -> list[str]:
    """Catch links left behind after moving a page. Ignore external and repository paths."""
    errors = []
    root = root.resolve()
    files = [root / "0-索引.md"]
    for section in ("A-立项", "B-重要设计", "C-调研", "D-迭代"):
        files.extend(sorted((root / section).rglob("*.md")))
    for path in files:
        if not path.is_file():
            continue
        for link in sorted(local_targets(path.read_text(encoding="utf-8"))):
            if not link.endswith(".md") or link.startswith("/") or ":" in link:
                continue
            target = (path.parent / link).resolve()
            if target.is_relative_to(root) and not target.is_file():
                errors.append(f"{path.relative_to(root)}: 文档链接目标不存在 {link}")
    return errors


def check_project_docs(root: Path) -> list[str]:
    """Check a complete local Markdown library without inferring release status from Git."""
    errors = []
    index = root / "0-索引.md"
    project = root / "A-立项"
    releases = project / "release"
    if not index.is_file():
        errors.append(f"{index}: 缺少总索引")
    entries = quality.index_entries(index.read_text(encoding="utf-8")) if index.is_file() else set()
    targets = {entry.partition("#")[0] for entry in entries}
    if (root / "manifest.json").exists():
        import project_manifest
        try:
            project_manifest.read(root)
        except (ValueError, OSError) as err:
            errors.append(f"manifest.json {err}")
    errors.extend(check_project_sections(root, targets))
    errors.extend(check_library_links(root))
    if not releases.is_dir():
        errors.append(f"{releases}: 缺少单版说明目录")
    pages = {}
    paths = {name: project / f"A{i}-{name}.md" for i, name in enumerate(PROJECT_PAGES, 1)}
    for name, path in paths.items():
        if not path.is_file():
            errors.append(f"{path}: 缺少立项文档")
            continue
        if path.relative_to(root).as_posix() not in targets:
            errors.append(f"{index}: 未链接 {path.name}")
        pages[name] = path.read_text(encoding="utf-8")
        errors.extend(check_document(pages[name], str(path), Path(f"{name}模板.md")))
    for path in sorted(project.glob("*.md")):
        if path not in paths.values():
            errors.append(f"{path}: 请按立项目录合并或迁移额外正文")

    history = named_sections(pages.get("版本历史", ""), 2).get("正式发布", "")
    indexed = {row[0].strip("`") for header in table_headers(history) if header[0] == "版本"
               for row in table_rows(history, header) if row}
    roadmap = named_sections(pages.get("产品路标", ""), 2).get("功能清单", "")
    for header in table_headers(roadmap):
        if header[0] != "功能":
            continue
        for row in table_rows(roadmap, header):
            if len(row) != 5 or not all(row):
                errors.append("A3-产品路标.md: 每项功能须填写全部五列")
                continue
            feature, _, state, version, evidence = row
            if state.strip("*`") == "已发布":
                note_links = local_targets(version + " " + evidence)
                visible = MARKDOWN_LINK.sub(r"\1", version)
                versions = re.findall(rf"(?<![\d.]){RELEASE_VERSION.pattern}(?![\d.+-])", visible)
                if not any(v in indexed and f"release/{v}.md" in note_links for v in versions):
                    errors.append(f"A3-产品路标.md: 已发布功能“{feature}”须指向 A4 对应的单版说明")
    notes = {path.stem: path for path in releases.glob("*.md") if path.is_file()}
    for version, path in sorted(notes.items()):
        if not RELEASE_VERSION.fullmatch(version) or version not in indexed:
            errors.append(f"{path}: 文件名须为 A4 已登记的三段式版本号")
        content = path.read_text(encoding="utf-8")
        errors.extend(check_document(content, str(path), Path("发布说明模板.md")))
        title = next((name for level, name, _ in headings(content) if level == 1), "")
        if not re.search(rf"(?<![\d.]){re.escape(version)}(?![\d.+-])", title):
            errors.append(f"{path}: 标题须含版本号 {version}")
        if "../A4-版本历史.md" not in local_targets(content):
            errors.append(f"{path}: 缺少 A4-版本历史.md 回链")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--project-docs", type=Path, help="检查本地 Markdown 和 HTML 文档库的总索引、A–D 目录、正文模板与发布归档")
    modes.add_argument("--document", help="检查已实例化文档；- 表示从标准输入读取 Markdown")
    parser.add_argument("--template", type=Path, help="成品采用的模板；检查必需章节、模板外章节及固定表头，条件适用性须人工核对")
    parser.add_argument("--document-url", action="append", default=[], help="成品自身 URL；可重复传入 Wiki / Docx 地址")
    args = parser.parse_args()

    if args.template and not args.document:
        parser.error("--template 必须与 --document 一起使用")
    if args.document_url and not args.document:
        parser.error("--document-url 必须与 --document 一起使用")
    if args.project_docs:
        errors = check_project_docs(args.project_docs)
        errors.extend(quality.vault(args.project_docs))
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        print("检查通过：总索引、A–D 目录、正文结构、标题编号、图表与列表比例、术语来源比例及 release 归档。请复核信息拆分、来源及交付证据。")
        return 0
    paths = [args.document] if args.document else [SKILL_ROOT / "references" / name for name in TEMPLATES]
    errors: list[str] = []
    if not args.document:
        discovered = {
            path.relative_to(SKILL_ROOT / "references").as_posix()
            for root in TEMPLATE_ROOTS
            for path in root.rglob("*模板.md")
        }
        expected = set(TEMPLATES)
        for name in sorted(discovered - expected):
            errors.append(f"{name}: 新模板未加入模板检查清单")
        for name in sorted(expected - discovered):
            errors.append(f"{name}: 检查清单引用的模板文件不存在")
    for path in paths:
        if args.document:
            if path == "-":
                content = sys.stdin.read()
            else:
                document_path = Path(path)
                if not document_path.is_file():
                    errors.append(f"{path}: 文件不存在")
                    continue
                content = document_path.read_text(encoding="utf-8")
            if args.template and not args.template.is_file():
                errors.append(f"{args.template}: 模板文件不存在")
                continue
            iteration = args.template is not None and args.template.name == STAGE_TEMPLATES["测试报告"]
            if path.endswith(".html") or iteration:
                content, issues = read_html_document(content, path, iteration=iteration)
                errors.extend(issues)
            if not content.lstrip().startswith(("<fragment ", "<title>")):
                errors.extend(quality.metrics(content, path)[2])
                if Path(path).name == quality.GLOSSARY:
                    errors.extend(quality.glossary(content)[2])
            errors.extend(check_document(content, path, args.template, tuple(args.document_url)))
        else:
            if not path.is_file():
                errors.append(f"{path}: 文件不存在")
                continue
            errors.extend(check_template(path))

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    mode = "成品文档" if args.document else "模板"
    print(f"检查通过：{len(paths)} 个{mode}的静态标记、表格列数及已支持的结构规则")
    if args.document and args.template and args.template.name in MANUAL_BOUNDARIES:
        print(f"人工核对范围：{MANUAL_BOUNDARIES[args.template.name]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
