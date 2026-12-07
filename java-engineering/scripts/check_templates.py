#!/usr/bin/env python3
"""检查 Java Engineering 文档模板中的说明、结构和变量标记。"""

from __future__ import annotations

import argparse
from collections import Counter
from html.parser import HTMLParser
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from document_structures import MANUAL_BOUNDARIES, STRUCTURES, Section


SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOTS = (
    SKILL_ROOT / "references" / "定向模板",
    SKILL_ROOT / "references" / "Java项目" / "文档",
    SKILL_ROOT / "references" / "Java项目" / "测试",
    SKILL_ROOT / "references" / "Java项目" / "重构",
)
TEMPLATES = (
    "定向模板/资源选择策略目录模板.md",
    "Java项目/文档/API接入手册模板.md",
    "Java项目/文档/API文档模板.md",
    "Java项目/文档/API场景操作指南模板.md",
    "Java项目/文档/消息协议模板.md",
    "Java项目/文档/项目变更方案模板.md",
    "Java项目/文档/技术方案实施模板.md",
    "Java项目/文档/优化目标模板.md",
    "Java项目/文档/兼容性分析模板.md",
    "Java项目/文档/相关服务适配设计模板.md",
    "Java项目/文档/项目介绍模板.md",
    "Java项目/文档/项目设计模板.md",
    "Java项目/文档/方案调研模板.md",
    "Java项目/文档/规范类文档模板.md",
    "Java项目/测试/基线测试文档模板.md",
    "Java项目/测试/测试报告模板.md",
    "Java项目/重构/重构验收文档模板.md",
)
# Native Lark exports retain tables and resource tags. Their visible text is still checked.
NATIVE_MARKUP = re.compile(
    r"</?(?:table|colgroup|col|thead|tbody|tr|th|td|p|br|a|code|b|u|em|span|whiteboard|img|source|sheet|bitable)(?=[\s/>])[^>]*>"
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
NORMATIVE_FIELD_HEADER = ["字段路径", "描述", "数据类型", "必填/出现条件", "约束", "示例值"]
NORMATIVE_CHECK_HEADER = ["检查项", "输入/操作", "预期结果", "检查方法"]
NORMATIVE_EVIDENCE_HEADER = ["规则范围", "依据与定位", "支撑内容", "当前状态"]
RESEARCH_SCENE_HEADER = ["场景", "触发条件", "参与模块与职责", "当前行为与结果"]
RESEARCH_FINDING_HEADER = ["发现", "事实与证据", "对方案的影响"]
RESEARCH_COMPARE_HEADER = ["方案", "目标覆盖", "主要变化", "成本与限制", "采用建议"]
RESEARCH_CHANGE_HEADER = ["对象", "当前职责与行为", "目标职责与行为", "影响与处理"]
RESEARCH_VERIFY_HEADER = ["验证项", "验证方法", "通过条件", "未通过的影响"]
RESEARCH_EVIDENCE_HEADER = ["证据", "来源位置", "版本与环境", "时间范围", "覆盖限制"]
REPORT_RUN_HEADER = ["运行编号", "执行时间", "环境", "测试模式", "实际服务版本与 Mock 身份", "数据前提", "执行入口"]
REPORT_SCOPE_HEADER = ["验证对象", "实际参与方", "入口与终点", "未覆盖范围"]
REPORT_REPLAY_HEADER = ["输入来源", "时间窗口", "总体数量", "回放数量", "处理规则"]
REPORT_SUMMARY_HEADER = ["场景组", "通过", "失败", "跳过", "未运行", "结论", "证据"]
REPORT_COMPARE_HEADER = ["场景", "基线结果", "候选结果", "判定依据", "判定"]
REPORT_ISSUE_HEADER = ["问题", "影响范围", "处理责任", "复验条件"]
REPORT_VERSION_HEADER = ["对象", "版本或标识", "实际环境", "证据"]
REPORT_CASE_HEADER = ["用例 ID", "输入与前置", "执行入口与参与方差异", "预期", "实际观察", "结果", "证据"]
REPORT_TERM_HEADER = ["术语", "定义"]
REPORT_HISTORY_HEADER = ["对象", "对比基线", "当前定义", "影响"]
TABLE_INDEX_HEADER = ["键/索引名", "类型", "列及顺序", "保护的不变量或支撑的查询", "查询过滤/排序形状", "规模与批量依据"]
TABLE_QUERY_HEADER = ["所属模块与查询入口", "SQL 与关键参数", "涉及表、条件与排序", "预期索引", "执行计划与实际命中索引", "读行或锁定范围", "结论与证据"]
EXTERNAL_DEPENDENCY_HEADER = ["依赖与用途", "提供方", "复用结论与依据", "现状与缺口", "本方改动", "对方配合", "就绪条件"]
EXTERNAL_DEPENDENCY_LABELS = ("协作结论", "契约与交接", "状态与失败", "联调与发布")
KEY_DESIGN_HEADER = ["设计主题", "原有缺点", "调整方法", "具体收益", "详细设计"]
IMPLEMENTATION_LIST_HEADERS = {
    "资产清单": ["资源名称", "用途／设计目的", "环境", "规格与容量依据", "配置来源", "生命周期与保留", "访问策略", "责任方"],
    "外部依赖清单": ["依赖方与能力", "设计目的", "版本与契约", "可用性与容量约束", "超时与重试", "故障影响", "责任方", "验证依据"],
    "交互定义清单": ["交互名称", "设计目的", "参与方与方向", "契约位置", "接入动作", "验证依据"],
    "系统定义清单": ["规则／参数名称", "控制目标", "适用范围", "值域／公式与单位", "对外契约位置", "内部实现／配置位置", "来源与责任方", "验证依据"],
    "配套测试文档": ["测试文档与章节", "覆盖范围", "测试策略与主要门槛", "验证证据"],
}


def without_fenced_code(content: str) -> list[str]:
    """Mask code fences without changing line numbers."""
    lines = []
    opener = ""
    for line in content.splitlines():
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


def project_change_design_sections() -> set[str]:
    """Use the maintained template as the list of allowed design chapters."""
    source = SKILL_ROOT / "references" / "Java项目" / "文档" / "项目变更方案模板.md"
    return set(named_sections(source.read_text(encoding="utf-8"), 2, 1, "设计"))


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


def check_api_operation(name: str, body: str, path: str) -> list[str]:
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
    # API 文档把示例内部的错误响应放在“使用示例”容器内，之后还会有
    # 外层固定“错误响应”容器。外层容器取最后一次出现，避免将示例内容误判为重复标签。
    for nested_label in ("错误响应", "错误与恢复"):
        positions = [index for index, (label, _) in enumerate(blocks) if label == nested_label]
        if len(positions) > 1:
            keep = positions[-1]
            blocks = [
                block for index, block in enumerate(blocks)
                if block[0] != nested_label or index == keep
            ]
    if explicit_reference:
        reference = explicit_reference[0][1].splitlines()
        first_line = next((line for line in reference if line.strip()), "")
        if not MARKDOWN_LINK.search(first_line):
            errors.append(f"{location}契约引用缺少具体操作定义的链接")
        if not blocks:
            return errors
    elif not blocks and not protocol_name:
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


def strict_json_errors(content: str, label: str) -> list[str]:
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


def check_query_plan(body: str, lead: str, path: str) -> list[str]:
    errors = []
    plan_count = table_headers(body).count(TABLE_QUERY_HEADER)
    no_queries = re.search(r"^\s*无适用查询[：:；;]\s*\S[^\n]*$", lead, re.M)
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
        if level == 2 and name == "表设计":
            errors.extend(check_query_plan(body, section_lead(lines, entries, position), path))
        if level == 2 and name == "模型设计":
            for label in ("设计目的", "主要模型及关系总览", "UML 类图"):
                if not re.search(r"\*\*" + re.escape(label) + r"[:：]?\*\*", body):
                    errors.append(f"{path}: 模型设计缺少固定标签“{label}”")
        if level == 3 and parent in {"流程设计", "API 设计", "任务设计", "表设计"} and name not in module_names:
            errors.append(f"{path}: “{parent}”的模块“{name}”未出现在第 4 章")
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


def check_normative_document(content: str, path: str) -> list[str]:
    errors: list[str] = []
    lines = content.splitlines()
    entries = headings(content)
    sections = [name for level, name, _ in entries if level == 2]
    template_order = (
        "目的与适用范围", "对象与术语", "通用规则", "类型与字段规范",
        "标准示例", "符合性检查", "扩展与兼容", "依据与实施边界",
    )
    required = ("目的与适用范围", "通用规则", "符合性检查", "依据与实施边界")
    for name in required:
        if name not in sections:
            errors.append(f"{path}: 缺少规范类文档核心章节“{name}”")
    if len(sections) != len(set(sections)):
        errors.append(f"{path}: 规范类文档二级章节重复")
    unexpected = [name for name in sections if name not in template_order]
    if unexpected:
        errors.append(f"{path}: 规范类文档存在模板外二级章节：{'、'.join(unexpected)}")
    if [name for name in sections if name in template_order] != [name for name in template_order if name in sections]:
        errors.append(f"{path}: 规范类文档章节顺序与模板不一致")

    expected_headers = {
        "类型与字段规范": (NORMATIVE_TYPE_HEADER, NORMATIVE_FIELD_HEADER),
        "符合性检查": (NORMATIVE_CHECK_HEADER,),
        "依据与实施边界": (NORMATIVE_EVIDENCE_HEADER,),
    }
    for position, (level, name, _) in enumerate(entries):
        if level != 2 or name not in expected_headers:
            continue
        body = section_body(lines, entries, position)
        actual = table_headers(body)
        expected = expected_headers[name]
        if name == "类型与字段规范":
            if not any(header in actual for header in expected):
                errors.append(f"{path}: 类型与字段规范缺少类型索引或字段表")
        elif expected[0] not in actual:
            errors.append(f"{path}: “{name}”表头与模板不一致")

    masked_lines = without_fenced_code(content)
    for index, line in enumerate(masked_lines[:-1]):
        header = table_cells(line)
        separator = table_cells(masked_lines[index + 1])
        if not header or "示例值" not in header or not separator or not all(
            TABLE_SEPARATOR.fullmatch(cell) for cell in separator
        ):
            continue
        column = header.index("示例值")
        for offset, row_line in enumerate(masked_lines[index + 2:], start=index + 3):
            row = table_cells(row_line)
            if row is None:
                break
            if len(row) <= column:
                continue
            value = row[column]
            if "`" in value or any(mark in value for mark in ("格式示意", "示例：", "例如：")):
                errors.append(f"{path}:{offset}: 示例值只填标量值本身")
    return errors


def check_research_skeleton(content: str, path: str, template_source: bool = False) -> list[str]:
    errors: list[str] = []
    chapter_names = [name for level, name, _ in headings(content) if level == 2]
    expected = ["结论", "现状", "方案", "验证"]
    valid = (expected + ["附录"],) if template_source else (expected, expected + ["附录"])
    if chapter_names not in valid:
        errors.append(f"{path}: 方案调研核心章节或顺序不符")
    chapters = named_sections(content, 2)
    required = (
        ("现状", "职责与流程", RESEARCH_SCENE_HEADER),
        ("现状", "关键发现", RESEARCH_FINDING_HEADER),
        ("方案", "变化与影响", RESEARCH_CHANGE_HEADER),
    )
    for chapter, section, header in required:
        children = named_sections(content, 3, 2, chapter)
        if section not in children:
            errors.append(f"{path}: “{chapter}”缺少“{section}”")
        elif header not in table_headers(children[section]):
            errors.append(f"{path}: “{section}”固定表头与模板不一致")
    if "推荐方案" not in named_sections(content, 3, 2, "方案"):
        errors.append(f"{path}: “方案”缺少“推荐方案”")
    if RESEARCH_VERIFY_HEADER not in table_headers(chapters.get("验证", "")):
        errors.append(f"{path}: “验证”固定表头与模板不一致")
    comparison = named_sections(content, 3, 2, "方案").get("方案对比")
    if template_source and comparison is None:
        errors.append(f"{path}: 模板缺少条件结构“方案对比”")
    elif comparison is not None and RESEARCH_COMPARE_HEADER not in table_headers(comparison):
        errors.append(f"{path}: “方案对比”固定表头与模板不一致")
    appendix = named_sections(content, 3, 2, "附录")
    if template_source:
        for section in ("术语定义", "契约明细", "证据与复现"):
            if section not in appendix:
                errors.append(f"{path}: 模板附录缺少条件结构“{section}”")
    if "证据与复现" in appendix and RESEARCH_EVIDENCE_HEADER not in table_headers(appendix["证据与复现"]):
        errors.append(f"{path}: “证据与复现”固定表头与模板不一致")
    return errors


def check_report_skeleton(content: str, path: str, template_source: bool = False) -> list[str]:
    errors: list[str] = []
    chapter_names = [name for level, name, _ in headings(content) if level == 2]
    expected = ["结论", "范围", "结果", "问题"]
    valid = (expected + ["附录"],) if template_source else (expected, expected + ["附录"])
    if chapter_names not in valid:
        errors.append(f"{path}: 测试报告核心章节或顺序不符")
    chapters = named_sections(content, 2)
    for section, header in (("范围", REPORT_RUN_HEADER), ("范围", REPORT_SCOPE_HEADER)):
        if header not in table_headers(chapters.get(section, "")):
            errors.append(f"{path}: “{section}”缺少固定表头：{'、'.join(header)}")
    result = named_sections(content, 3, 2, "结果")
    if "执行汇总" not in result:
        errors.append(f"{path}: “结果”缺少“执行汇总”")
    elif REPORT_SUMMARY_HEADER not in table_headers(result["执行汇总"]):
        errors.append(f"{path}: “执行汇总”固定表头与模板不一致")
    comparison = result.get("对照结果")
    if template_source and comparison is None:
        errors.append(f"{path}: 模板缺少条件结构“对照结果”")
    elif comparison is not None and REPORT_COMPARE_HEADER not in table_headers(comparison):
        errors.append(f"{path}: “对照结果”固定表头与模板不一致")
    replay = named_sections(content, 3, 2, "范围").get("流量回放输入")
    if template_source and replay is None:
        errors.append(f"{path}: 模板缺少条件结构“流量回放输入”")
    elif replay is not None and REPORT_REPLAY_HEADER not in table_headers(replay):
        errors.append(f"{path}: “流量回放输入”固定表头与模板不一致")
    issue_body = chapters.get("问题", "")
    no_issue = re.fullmatch(r"(?:本轮无问题|未发现问题|无待处理问题)[。.!！]?", issue_body.strip())
    if template_source or not no_issue:
        if REPORT_ISSUE_HEADER not in table_headers(issue_body):
            errors.append(f"{path}: “问题”缺少固定表头或明确的无问题结论")
    appendix = named_sections(content, 3, 2, "附录")
    appendix_headers = {
        "版本与环境": REPORT_VERSION_HEADER,
        "场景证据": REPORT_CASE_HEADER,
        "术语定义": REPORT_TERM_HEADER,
        "版本变化": REPORT_HISTORY_HEADER,
    }
    if template_source:
        for section in (*appendix_headers, "复现与清理"):
            if section not in appendix:
                errors.append(f"{path}: 模板附录缺少条件结构“{section}”")
    for section, header in appendix_headers.items():
        if section in appendix and header not in table_headers(appendix[section]):
            errors.append(f"{path}: “{section}”固定表头与模板不一致")
    return errors


def check_template(path: Path) -> list[str]:
    errors: list[str] = []
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if path.name in STRUCTURES:
        errors.extend(check_structure_declaration(content, path))
    first_heading_line = next((line for level, _, line in headings(content) if level == 1), None)
    is_api_scenario_guide = path.name == "API场景操作指南模板.md"
    is_normative_document = path.name == "规范类文档模板.md"
    is_research_document = path.name == "方案调研模板.md"
    is_test_report = path.name == "测试报告模板.md"
    if not (is_api_scenario_guide or is_normative_document or is_research_document or is_test_report) and (
        "目标与特性总览" not in content or "#目标与正文双向核对" not in content
    ):
        errors.append(f"{path}: 缺少总览组织依据或写后双向核对引用")
    if is_research_document:
        errors.extend(check_research_skeleton(content, str(path), template_source=True))
        if "#目标与正文双向核对" not in content:
            errors.append(f"{path}: 缺少写后双向核对引用")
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
    if path.name == "技术方案实施模板.md":
        lists = named_sections(content, 3, 2, "清单")
        for name, header in IMPLEMENTATION_LIST_HEADERS.items():
            if header not in table_headers(lists.get(name, "")):
                errors.append(f"{path}: {name}缺少固定表头")
    if is_normative_document:
        required_sections = ("目的与适用范围", "通用规则", "符合性检查", "依据与实施边界")
        found_sections = {name for level, name, _ in headings(content) if level == 2}
        missing_sections = [section for section in required_sections if section not in found_sections]
        if missing_sections:
            errors.append(f"{path}: 缺少规范类文档核心章节 {', '.join(missing_sections)}")
        for header in (
            NORMATIVE_TYPE_HEADER, NORMATIVE_FIELD_HEADER,
            NORMATIVE_CHECK_HEADER, NORMATIVE_EVIDENCE_HEADER,
        ):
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


CATALOG_CHAPTERS = ['资源类型范围', '选择模型', '策略分类', '适用范围', '默认策略', '策略组合示例']
CATALOG_GROUPS = ['分派规则', '类别默认策略', '用途默认策略']
CATALOG_DISPATCH_HEADER = ['分派对象', '调用入口', '判别字段与条件', '完整策略实现', '状态']
CATALOG_SCENE_HEADER = ['场景', '识别方', '传入的请求', '分派依据', '接入状态']
CATALOG_LABELS = ['分派条件', '输入与规则', '无匹配与失败', '实现与验证']

def check_strategy_catalog(content: str, path: str = 'catalog') -> list[str]:
    entries = headings(content)
    lines = content.splitlines()
    errors = []
    chapter_levels = {level for level, name, _ in entries if name in CATALOG_CHAPTERS}
    if len(chapter_levels) != 1:
        return [f'{path}: 六个主章节必须同级']
    level = chapter_levels.pop()
    actual = [name for lvl, name, _ in entries if lvl == level]
    if actual != CATALOG_CHAPTERS:
        errors.append(f'{path}: 主章节须按模板保留六项，当前为 {actual}')
    default_pos = next((i for i,e in enumerate(entries) if e[0] == level and e[1] == '默认策略'), None)
    if default_pos is None:
        return errors + [f'{path}: 缺少默认策略章节']
    end = next((i for i in range(default_pos+1,len(entries)) if entries[i][0] <= level),len(entries))
    inside = entries[default_pos+1:end]
    groups = [name for lvl,name,_ in inside if lvl == level+1]
    if groups != CATALOG_GROUPS:
        errors.append(f'{path}: 默认策略的直接子章只能是 {CATALOG_GROUPS}；调用方场景与公共规则不得混入')
    group = ''
    for pos in range(default_pos+1,end):
        lvl,name,line = entries[pos]
        if lvl == level+1:
            group = name
        elif lvl == level+2 and group in ('类别默认策略','用途默认策略'):
            prefix = '类别' if group == '类别默认策略' else '用途'
            if not re.fullmatch(prefix+r' \| [^|]+ - `?[a-z][a-z0-9_]*`?',name):
                errors.append(f'{path}:{line+1}: 并列标题须为 {prefix} | 中文描述 - code')
            body = section_body(lines,entries,pos)
            positions = [body.find('**'+label+'**') for label in CATALOG_LABELS]
            if any(p < 0 for p in positions) or positions != sorted(positions):
                errors.append(f'{path}:{line+1}: 默认条目须按顺序写 {CATALOG_LABELS}')
        elif lvl > level+2:
            errors.append(f'{path}:{line+1}: 默认条目使用固定说明项，不另起叙事性子章')
    default_body = section_body(lines,entries,default_pos)
    if CATALOG_DISPATCH_HEADER not in table_headers(default_body):
        errors.append(f'{path}: 分派表缺少固定字段 {CATALOG_DISPATCH_HEADER}')
    combo_pos = next((i for i,e in enumerate(entries) if e[0] == level and e[1] == '策略组合示例'),None)
    if combo_pos is not None and CATALOG_SCENE_HEADER not in table_headers(section_body(lines,entries,combo_pos)):
        errors.append(f'{path}: 调用方场景表须说明识别方、真实请求、分派依据和接入状态')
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
        if not any(option in actual for option in alternatives):
            errors.append(f"{location}: 缺少固定表头：{'、'.join(header)}")
    # Optional tables may be removed, but retained tables keep their fixed columns.
    for header in actual:
        candidates = [item for item in expected if item[0] == header[0]]
        if not candidates and not rule.additional_tables:
            errors.append(f"{location}: 保留表格须使用模板固定表头，未识别“{header[0]}”")
        if candidates and header not in candidates and not any(
            header == [cell for cell in item if cell not in rule.omit_columns] for item in candidates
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


def check_declared_structure(content: str, label: str, template_name: str) -> list[str]:
    rules = STRUCTURES[template_name]
    source_path = next(SKILL_ROOT / "references" / name for name in TEMPLATES if Path(name).name == template_name)
    source_lines, source_entries, source_parents = structure_nodes(source_path.read_text(encoding="utf-8"))
    lines, entries, parents = structure_nodes(content)
    source_base = source_entries[0][0] if template_name == "API接入手册模板.md" else structure_base(source_entries, rules)
    roots: list[int | None] = [None]
    if template_name == "API接入手册模板.md":
        # A fragment can start at any heading level, be embedded in its API parent,
        # and repeat. Either retained marker locates an incomplete workflow too.
        roots = []
        workflow_children = {rule.path[1] for rule in rules if len(rule.path) == 2}
        for pos, (_, _, _) in enumerate(entries):
            lead = section_lead(lines, entries, pos)
            has_scope = any(header[0] == "接入方" for header in table_headers(lead))
            has_child = any(parent == pos and any(structure_name_matches(p, entries[i][1]) for p in workflow_children)
                            for i, parent in enumerate(parents))
            if has_scope or has_child:
                roots.append(pos)
        if not roots:
            return [f"{label}: 未找到接入目标片段；须保留设计目的、适用信息与交互流程与步骤"]
    errors = []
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
                if rule.required and not re.sub(r"(?m)^\s*#+\s+.*$", "", body).strip():
                    errors.append(f"{location}: 必需章节没有正文")
                errors.extend(structure_label_errors(lead, rule.labels, location))
                errors.extend(structure_table_errors(lead, source_body, rule, location))
                if template_name == "API文档模板.md" and rule.path == ("API", "*", "*"):
                    errors.extend(check_api_operation(entries[pos][1], body, location))
                if template_name == "项目设计模板.md":
                    if rule.path == ("关键交互", "外部依赖设计"):
                        # Existing dependency checker uses relative heading levels.
                        relative = re.sub(r"(?m)^(#{1,6})(?= )", lambda m: "#" * (len(m[1]) - base + 1), body)
                        errors.extend(check_external_dependencies(relative, location))
    return errors


def check_document(
    content: str, label: str, template: Path | None = None, document_urls: tuple[str, ...] = ()
) -> list[str]:
    errors: list[str] = []
    errors.extend(strict_json_errors(content, label))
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
        if template.name == "项目变更方案模板.md":
            errors.extend(check_project_change_document(content, label, document_urls))
        elif template.name == "资源选择策略目录模板.md":
            errors.extend(check_strategy_catalog(content, label))
        elif template.name == "规范类文档模板.md":
            errors.extend(check_normative_document(content, label))
        elif template.name == "方案调研模板.md":
            errors.extend(check_research_skeleton(content, label))
        elif template.name == "测试报告模板.md":
            errors.extend(check_report_skeleton(content, label))
        elif template.name in STRUCTURES:
            errors.extend(check_declared_structure(content, label, template.name))
        else:
            errors.append(f"{label}: 暂无 {template.name} 的自动结构检查；须逐项人工核对")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document", help="检查已实例化文档；- 表示从标准输入读取 Markdown")
    parser.add_argument("--template", type=Path, help="成品采用的 17 份模板之一；检查必需章节及保留结构的固定表头，条件适用性须人工核对")
    parser.add_argument("--document-url", action="append", default=[], help="成品自身 URL；可重复传入 Wiki / Docx 地址")
    args = parser.parse_args()

    if args.template and not args.document:
        parser.error("--template 必须与 --document 一起使用")
    if args.document_url and not args.document:
        parser.error("--document-url 必须与 --document 一起使用")
    paths = [args.document] if args.document else [SKILL_ROOT / "references" / name for name in TEMPLATES]
    errors: list[str] = []
    if not args.document:
        discovered = {
            path.relative_to(SKILL_ROOT / "references").as_posix()
            for root in TEMPLATE_ROOTS
            for path in root.rglob("*模板.md")
        }
        redirects = {"Java项目/文档/目标拆解模板.md", "Java项目/重构/能力退化分析模板.md"}
        expected = set(TEMPLATES) | redirects
        for name in redirects:
            text = (SKILL_ROOT / "references" / name).read_text()
            if "已归并" not in text or "技术方案文档体系" not in text:
                errors.append(f"{name}: 旧模板必须只保留归并导航")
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
