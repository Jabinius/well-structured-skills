"""Audit the published document, not the template skeleton. Python standard library only."""
from __future__ import annotations

import argparse
import csv
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

TITLE = re.compile(r"^(#{1,6})\s+(.+)$")
TITLE_FIELD = re.compile(r"""(?:title|'title'|"title")\s*:(?:\s+(.*))?""")
NUMBER = re.compile(r"^(\d+(?:\.\d+)*)[、.]?\s+")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
LINK = re.compile(r"""!?\[[^\]\n]*\]\(([^()\s]+)(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'))?\)""")
GLOSSARY = "0-术语表.md"
DOC_MAP = "文档地图.canvas"
HEADER = ["术语", "口径", "含义与适用边界", "定义依据", "设计中的用法"]


class Report(HTMLParser):
    """Read visible headings, paragraphs, evidence and table cells of a static report."""
    TEXT_BLOCKS = {"p", "li", "pre", "h1", "h2", "h3", "h4", "h5", "h6"}
    CELL_BLOCKS = TEXT_BLOCKS | {"div"}
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__()
        self.lines, self.links, self.row, self.buf = [], [], [], []
        self.block = self.url = None
        self.hidden_depth = 0
        self.main = False
        self.in_main = False
        self.ids = set()
        self.rowspans = {}

    @staticmethod
    def span(value, limit):
        try:
            size = int(value or "1")
        except ValueError:
            return 1
        return min(size, limit) if size >= 0 else 1

    def skip_occupied(self):
        # Keep the original text once. Covered columns occupy space without adding facts.
        while len(self.row) in self.rowspans:
            self.row.append("")

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if self.hidden_depth or tag in ("script", "style", "template") or "hidden" in attr:
            if tag not in self.VOID:
                self.hidden_depth += 1
            return
        self.start_visible(tag, attr)

    def start_visible(self, tag, attr):
        if "id" in attr:
            self.ids.add(attr["id"])
        if tag == "main":
            self.in_main = True
        if not self.in_main:
            return
        if tag == "a" and attr.get("href"):
            self.links.append(attr["href"])
            if self.block:
                self.buf.append("[")
                self.url = attr["href"]
        if tag in ("table", "thead", "tbody", "tfoot"):
            self.rowspans.clear()
            if tag == "table":
                self.lines.append("")
        elif tag == "tr":
            self.row, self.header = [], False
            # rowspan=0 extends to the end of this row group.
            self.rowspans = {i: max(0, n - 1) for i, n in self.rowspans.items() if n != 1}
            self.skip_occupied()
        elif tag in ("th", "td"):
            self.cell_has_text = False
            self.colspan = self.span(attr.get("colspan"), 1000) or 1
            self.rowspan = self.span(attr.get("rowspan"), 65534)
        # A block inside a cell separates text within that cell. Emitting it as
        # a standalone paragraph would split the table before subsequent rows.
        if self.block in ("td", "th") and tag in self.CELL_BLOCKS:
            self.buf.append(" ")
        elif tag in self.TEXT_BLOCKS or tag in ("td", "th"):
            self.block, self.buf = tag, []
        elif tag == "code":
            self.buf.append("`")
        elif tag == "br":
            self.buf.append(" ")

    def handle_data(self, data):
        if self.block and not self.hidden_depth:
            self.buf.append(data)
            if self.block in ("td", "th") and data.strip():
                self.cell_has_text = True

    def handle_endtag(self, tag):
        if self.hidden_depth:
            if tag not in self.VOID:
                self.hidden_depth -= 1
            return
        self.end_visible(tag)

    def end_visible(self, tag):
        if tag == "main":
            self.main = self.in_main
            self.in_main = False
        if not self.in_main:
            return
        if tag == "tr" and self.row:
            self.lines.append("| " + " | ".join(self.row) + " |")
            if self.header:
                self.lines.append("|" + "---|" * len(self.row))
        elif self.block in ("td", "th") and tag in self.CELL_BLOCKS:
            self.buf.append(" ")
        elif tag == "a" and self.block and self.url:
            self.buf.append("](" + self.url + ")")
            self.url = None
        elif tag == "code":
            self.buf.append("`")
        elif tag == self.block:
            value = " ".join("".join(self.buf).split())
            if tag in ("th", "td"):
                self.header = tag == "th"
                start = len(self.row)
                # Empty links and code tags add Markdown syntax but no visible value.
                self.row.append(value.replace("|", r"\|") if self.cell_has_text else "")
                self.row.extend([""] * (self.colspan - 1))
                if self.rowspan != 1:
                    for column in range(start, start + self.colspan):
                        self.rowspans[column] = self.rowspan
                self.skip_occupied()
            else:
                prefix = "#" * int(tag[1]) + " " if tag.startswith("h") else "- " if tag == "li" else ""
                self.lines.extend(("", prefix + value, ""))
            self.block = None


class IterationReport(Report):
    """Keep HTML-only evidence before converting the report to Markdown."""
    def __init__(self):
        super().__init__()
        self.headings = []
        self.errors = []
        self.columns = []
        self.in_cell = False

    def start_visible(self, tag, attr):
        if attr.get("id") and attr["id"] in self.ids:
            self.errors.append(f'{self.getpos()[0]}: 重复的 id="{attr["id"]}"')
        super().start_visible(tag, attr)
        if not self.in_main:
            return
        if tag in ("h1", "h2"):
            self.headings.append((tag, attr.get("id")))
        elif tag == "table":
            self.columns = []
        elif tag == "td":
            self.in_cell = True
            self.div_depth = 0
            self.wrapped = self.outside = False
            index = len(self.row)
            self.column = self.columns[index] if index < len(self.columns) else ""
            if not self.column or attr.get("data-label") != self.column:
                self.errors.append(f'{self.getpos()[0]}: 第 {index + 1} 列 data-label 须匹配表头“{self.column}”')
        elif self.in_cell:
            if tag == "div":
                self.wrapped = True
                self.div_depth += 1
            elif not self.div_depth:
                self.outside = True

    def handle_data(self, data):
        if self.in_cell and not self.hidden_depth and not self.div_depth and data.strip():
            self.outside = True
        super().handle_data(data)

    def end_visible(self, tag):
        if self.in_cell:
            if tag == "div":
                self.div_depth -= 1
            elif tag == "td":
                if not self.wrapped or self.div_depth or self.outside:
                    self.errors.append(f"{self.getpos()[0]}: “{self.column}”列的 td 内容须放在 div 内")
                self.in_cell = False
        elif self.in_main and tag == "tr":
            if not self.row:
                self.errors.append(f"{self.getpos()[0]}: 表格行缺少单元格")
            elif self.header:
                self.columns = self.row
        super().end_visible(tag)


def html_body(source, *, iteration=False):
    doc = IterationReport() if iteration else Report()
    doc.feed(source)
    doc.close()
    return "\n".join(doc.lines), doc


def frontmatter_end(rows):
    """Return the first body index, preserving original line numbers for diagnostics."""
    if not rows or rows[0].removeprefix("\ufeff").rstrip() != "---":
        return 0
    return next((i + 1 for i, row in enumerate(rows) if i and row.rstrip() in ("---", "...")), 0)


def title_errors(body, label, heading):
    """Compare the default Obsidian title only. Other property names belong to the vault."""
    if not body.startswith(("---", "\ufeff---")):
        return []
    rows = body.splitlines()
    end = frontmatter_end(rows)
    if not end:
        if any(TITLE_FIELD.fullmatch(row.lstrip()) for row in rows[1:]):
            return [f"{label}:1: YAML title 所在的页首属性缺少结束标记"]
        return []
    # A nested title (for instance in a related document) does not name this page.
    fields = rows[1:end - 1]
    indent = min((len(s) - len(s.lstrip()) for s in fields if s.strip() and not s.lstrip().startswith("#")),
                 default=0)
    seen = False
    for n, row in enumerate(fields, 2):
        field = TITLE_FIELD.fullmatch(row[indent:])
        if not field:
            continue
        if seen:
            return [f"{label}:{n}: YAML title 重复"]
        seen = True
        raw = (field[1] or "").strip()
        if re.fullmatch(r"[>|][-+]?(?:\s+#.*)?", raw):
            parts = []
            for continuation in rows[n:end - 1]:
                if continuation.strip() and not continuation[indent:].startswith(" "):
                    break
                parts.append(continuation.strip())
            value = (" " if raw.startswith(">") else "\n").join(parts).strip()
        elif raw.startswith(("'", '"')):
            # Keep hashes inside quotes, decode doubled apostrophes and escaped double quotes.
            quoted = re.fullmatch(r"""('(?:[^']|'')*'|"(?:[^"\\]|\\.)*")(?:\s+#.*)?""", raw)
            if not quoted:
                return [f"{label}:{n}: 请核对 YAML title 的引号"]
            try:
                value = json.loads(quoted[1]) if raw[0] == '"' else quoted[1][1:-1].replace("''", "'")
            except ValueError:
                return [f"{label}:{n}: 请核对 YAML title 的转义"]
        else:
            value = re.split(r"(?:^|\s+)#", raw, maxsplit=1)[0]
        if not value or value != heading:
            return [f"{label}:{n}: YAML title“{value}”须与一级标题“{heading}”一致（含序号）"]
    return []


def lines(body):
    """Skip metadata and opaque code. A code example is a single textual unit."""
    rows = body.splitlines()
    front = frontmatter_end(rows)
    fence = ""
    for n, line in enumerate(rows, 1):
        if n <= front:
            continue
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line.strip()):
                fence = ""
            elif diagram:
                material.append(line.strip())
            if not fence and diagram:
                yield n, "figure", diagram_units(material)
            continue
        match = FENCE.match(line)
        if match:
            fence = match[1]
            diagram = match[2].strip().lower() == "mermaid"
            if diagram:
                material = []
            else:
                yield n, "example", 1
            continue
        yield n, "line", line.strip()


def diagram_units(material):
    # One explicit relation per statement, or one child per branch of a mind map.
    data = [v for v in material if v and not v.startswith("%%")]
    if len(data) < 2:
        return 0
    if data[:1] == ["mindmap"]:
        return max(1, len(data) - 2)
    return max(1, sum(bool(re.search(r"--+>|->>|==>|-\.->|--+|\.\.|\|[{}o]", v)) for v in data))


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def metrics(body, label):
    path, errors = [], []
    titles = [""] * 6
    visual = prose = 0
    paragraph = table = navigation = False
    items = list(lines(body))
    for i, (n, kind, line) in enumerate(items):
        if kind != "line":
            visual += line if kind == "figure" else 0
            prose += kind == "example"
            paragraph = table = navigation = False
            continue
        match = TITLE.match(line)
        if match:
            level = len(match[1])
            if level == 1 and not path:
                errors.extend(title_errors(body, label, match[2]))
            if level > len(path) + 1:
                errors.append(f"{label}:{n}: 标题跳级")
            path += [0] * (level - len(path))
            path = path[:level]
            path[-1] += 1
            number = ".".join(map(str, path))
            prefix = NUMBER.match(match[2])
            name = match[2][prefix.end():] if prefix else ""
            # Under direction → scenario, an integer before the dash is a wire type.
            titles[level - 1] = name
            message_type = (level >= 4 and re.fullmatch(r".+→.+", titles[level - 3])
                            and re.fullmatch(r"[0-9]+\s+—\s+\S.*", name))
            repeated = NUMBER.match(name) and not (message_type or re.match(r"\d+\.\d+\.\d+\s+", name))
            if not prefix or prefix[1] != number or not name.strip() or repeated:
                errors.append(f"{label}:{n}: 标题须以唯一的 {number} 开始")
            paragraph = table = navigation = False
            continue
        following = items[i + 1][2] if i + 1 < len(items) else ""
        if line.startswith("|") and line.endswith("|"):
            if cells(line) in (["文档", "解决的问题"], ["材料", "解决的问题"]):
                navigation = True
            if re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", line):
                table = True
            elif isinstance(following, str) and re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", following):
                table = False
            elif table and not navigation and any(cells(line)):
                visual += 1
            paragraph = False
            continue
        table = navigation = False
        item = re.match(r"^(?:[-+*]|\d+[.)])\s+(.+)", line)
        value = (item[1] if item else line).lstrip("> ").strip()
        if (not value or re.fullmatch(r"[-*_]{3,}|<!--.*-->|(?:\*\*[^*]+\*\*)", value)
                or value.startswith("[!") or re.fullmatch(r"(?:\[[^\]]+\]\([^)]+\)[ ·]*)+", value)):
            paragraph = False
            continue
        if item or re.search(r"!\[[^\]]*\]\([^)]+\)|!\[\[.+?\]\]|<img\b|<svg\b", value):
            visual += 1
            paragraph = bool(item)
        elif not paragraph:
            prose += 1
            paragraph = True
    if not path:
        errors.append(f"{label}: 缺少标题")
    total = visual + prose
    if total == 0 or not total <= 5 * visual <= 4 * total:
        errors.append(f"{label}: 图表与列表 {visual}/{total}，须在 20%–80%")
    return visual, total, errors


def glossary(body):
    errors, terms, standard = [], set(), 0
    table = False
    for n, kind, line in lines(body):
        if kind != "line" or not line.startswith("|"):
            table = False
            continue
        row = cells(line)
        if row == HEADER:
            table = True
            continue
        if not table or re.match(r"^\|\s*:?-", line):
            continue
        if len(row) != 5 or not all(row) or row[1] not in ("行业", "项目"):
            errors.append(f"{GLOSSARY}:{n}: 须填全术语、口径、含义、依据、设计用法")
            continue
        name, kind, _, source, use = row
        term = re.sub(r"[`\s*]", "", name).casefold()
        if term in terms:
            errors.append(f"{GLOSSARY}:{n}: 重复术语 {name}")
            continue
        terms.add(term)
        if not LINK.search(use) or not LINK.search(source):
            errors.append(f"{GLOSSARY}:{n}: 须链接可查依据和实际用例")
        if kind == "行业":
            if any(urlsplit(link).scheme == "https" and urlsplit(link).hostname for link in LINK.findall(source)):
                standard += 1
            else:
                errors.append(f"{GLOSSARY}:{n}: 行业条目缺少 HTTPS 原始定义")
    if not terms or not len(terms) <= 10 * standard <= 5 * len(terms):
        errors.append(f"{GLOSSARY}: 权威名词 {standard}/{len(terms)}，须在 10%–50%")
    return standard, len(terms), errors


def targets(body, *, navigation=False, wiki=False):
    """Read visible links. Exclude image sources and empty labels when checking navigation."""
    text = "\n".join(line for _, kind, line in lines(body) if kind == "line")
    text = re.sub(r"(?<!`)(`+)(?!`).*?\1(?!`)", "code", text)
    text = re.sub(r"<!--.*?-->|%%.*?%%", "", text, flags=re.S)
    for match in LINK.finditer(text):
        if match.start() and text[match.start() - 1] == "\\":
            continue
        if navigation and (match[0].startswith("!") or not match[0].split("](", 1)[0][1:].strip()):
            continue
        url = match[1]
        yield url[1:-1] if url.startswith("<") and url.endswith(">") else url
    if wiki:
        for wiki in re.finditer(r"(?<![!\\])\[\[([^\]|\n]+?)(?:\\?\|([^\]\n]*))?\]\]", text):
            if wiki[2] is None or wiki[2].strip():
                yield wiki[1]


def index_entries(body):
    """Use the same visible destinations for all required entries in the root index."""
    return {unquote(url).removeprefix("./") for url in targets(body, navigation=True, wiki=True)}


def canvas_errors(root, board, anchors):
    """Verify navigation against the vault after a rename or heading change."""
    label = board.relative_to(root)
    try:
        data = json.loads(board.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        return [f"{label}: 无效的 JSON Canvas 文件 {exc}"]
    if not isinstance(data, dict) or not all(isinstance(data.get(k, []), list) for k in ("nodes", "edges")):
        return [f"{label}: nodes 和 edges 须为数组"]
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])
    if not nodes or not all(isinstance(o, dict) and isinstance(o.get("id"), str) and o["id"]
                            for o in nodes + edges):
        return [f"{label}: 需要带 id 的节点和连线"]
    errors = []
    identifiers = {node["id"] for node in nodes}
    if len({item["id"] for item in nodes + edges}) != len(nodes) + len(edges):
        errors.append(f"{label}: 节点或连线 ID 重复")
    for edge in edges:
        if edge.get("fromNode") not in identifiers or edge.get("toNode") not in identifiers:
            errors.append(f"{label}: {edge['id']} 的连线端点不存在")
    for node in nodes:
        if node.get("type") == "file":
            target = (root / node.get("file", "")).resolve()
            anchor = unquote(node.get("subpath", "")).removeprefix("#")
            if not target.is_relative_to(root) or not target.is_file():
                errors.append(f"{label}: 文件卡片目标不存在 {node.get('file')}")
            elif anchor and not anchor.startswith("^") and anchor not in anchors.get(target, set()):
                errors.append(f"{label}: 卡片中的标题不存在 {anchor}")
        if node.get("type") == "text":
            for _, kind, line in lines(node.get("text", "")):
                if kind == "line" and (title := TITLE.match(line)) and not NUMBER.match(title[2]):
                    errors.append(f"{label}: 卡片标题缺少序号 {title[2]}")
    return errors


def outline(body):
    """Preserve heading order and hierarchy for editorial review, excluding examples."""
    return ["  " * (len(match[1]) - 1) + match[2].strip()
            for _, kind, line in lines(body)
            if kind == "line" and (match := TITLE.match(line))]


def opening(body):
    """Preview the title and first two blocks without paths or link destinations."""
    excerpt, block = [], []
    count = 0
    for _, kind, line in lines(body + "\n\n"):
        if kind != "line":
            continue
        heading = TITLE.match(line)
        if block and (not line or heading):
            excerpt.append("\n".join(block[:4]) + ("\n…" if len(block) > 4 else ""))
            block = []
            count += 1
        if count == 2 or (heading and count):
            break
        if line:
            visible = LINK.sub(lambda m: m[0].split("](", 1)[0].lstrip("!["), line)
            if heading:
                excerpt.append(visible.lstrip("# "))
            else:
                block.append(visible)
    return "\n".join(excerpt)


def question_sections(body):
    """Expose overviews and problem statements for human review."""
    depth = 0
    for _, kind, line in lines(body):
        if kind != "line":
            continue
        heading = TITLE.match(line)
        if heading:
            level = len(heading[1])
            if level <= depth:
                depth = 0
            title = NUMBER.sub("", heading[2].strip())
            if not depth and (title == "概述" or re.search(
                    r"(调研问题|研究问题|用户与问题|用户问题|问题定义|问题陈述)", title)):
                depth = level
        if depth and line:
            yield line


def vault(root, verbose=False, csv_path=None, show_outline=False, show_openings=False,
          show_questions=False):
    root = root.resolve()
    errors, stats, anchors, links = [], {}, {}, {}
    good = terms = 0
    glossary_file = root / GLOSSARY
    index = root / "0-索引.md"
    entries = set()
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".md", ".html"} or not path.is_file() or any(p.startswith(".") for p in path.relative_to(root).parts):
            continue
        label = path.relative_to(root).as_posix()
        body = path.read_text(encoding="utf-8")
        visible, parsed_html = html_body(body) if path.suffix == ".html" else (body, None)
        if show_questions:
            section = list(question_sections(visible))
            if section:
                print(label, *section, sep="\n", end="\n\n")
        if show_openings:
            print(opening(visible), end="\n\n")
        if show_outline:
            print(label, *outline(visible), sep="\n")
        if path.suffix == ".html" and '<table id="case-results"' in body:
            from check_html_report import ReportParser, detail_metrics, check_html
            parsed = ReportParser()
            parsed.feed(body)
            parsed.close()
            stats[label] = detail_metrics(parsed)
            errors.extend(check_html(body, label, template_mode=False))
            continue
        body = visible
        if parsed_html is not None:
            links[path] = parsed_html.links
            anchors[path] = parsed_html.ids
        else:
            links[path] = list(targets(body))
            anchors[path] = {h.strip() for h in outline(body)}
            if path == index:
                entries = index_entries(body)
        num, total, issues = metrics(body, label)
        errors.extend(issues)
        stats[label] = (num, total)
        if path == glossary_file:
            good, terms, issues = glossary(body)
            errors.extend(issues)
            if verbose:
                print(f"权威名词 {good}/{terms}，请回查原始定义与适用性")
    if not glossary_file.is_file():
        errors.append(f"缺少项目术语表 {GLOSSARY}")
    elif GLOSSARY not in {url.partition("#")[0] for url in entries}:
        errors.append(f"总索引须链接 {GLOSSARY}")
    document_map = root / DOC_MAP
    if not document_map.is_file():
        errors.append(f"缺少文档地图 {DOC_MAP}")
    elif DOC_MAP not in entries:
        errors.append(f"总索引须链接 {DOC_MAP}")
    for board in root.rglob("*.canvas"):
        if board.is_file() and not any(p.startswith(".") for p in board.relative_to(root).parts):
            errors.extend(canvas_errors(root, board, anchors))
    # Obsidian 库常在仓库子目录内，源码、配置和构建脚本也属于文档依据。
    repository = next((parent for parent in (root, *root.parents) if (parent / ".git").exists()), root)
    for path, urls in links.items():
        for url in urls:
            target, _, anchor = unquote(url).partition("#")
            if ":" in target or target.startswith("/"):
                continue
            dest = (path.parent / target).resolve() if target else path
            if path == index and dest in (document_map, glossary_file) and not dest.is_file():
                continue  # Missing root files were reported above.
            if not dest.is_relative_to(root):
                if dest.is_relative_to(repository) and not dest.exists():
                    errors.append(f"{path.relative_to(root)}: 仓库内引用的文件或目录不存在 {url}")
                continue
            if not dest.exists() or (anchor and dest in anchors and anchor not in anchors[dest]):
                errors.append(f"{path.relative_to(root)}: 请核对链接 {url}")
    if csv_path:
        with Path(csv_path).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["相对路径", "图表及列表信息数", "全部信息数", "结构化呈现占比", "行业名词数",
                             "名词总数", "权威名词占比"])
            for label, (num, total) in stats.items():
                term_row = [good, terms, f"{good / terms:.1%}"] if label == GLOSSARY and terms else ["", "", ""]
                safe = "'" + label if label.startswith(("=", "+", "-", "@")) else label
                writer.writerow([safe, num, total, f"{num / total:.1%}" if total else "", *term_row])
    if verbose:
        for label, (num, total) in stats.items():
            print(f"{num}/{total} {num/max(1,total):.1%} {label}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="逐篇核对标题、图表与列表、术语及链接")
    parser.add_argument("root", type=Path)
    parser.add_argument("--csv", type=Path, help="导出逐篇分子、分母与占比")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--openings", action="store_true", help="仅展示标题和开头供独立试读，内容含义需人工复核")
    view.add_argument("--questions", action="store_true", help="抽取概述和问题章节，供人工复核定义、举例和范围")
    view.add_argument("--outline", action="store_true", help="按文档顺序列出各级标题供人工复核")
    args = parser.parse_args()
    if args.csv and args.csv.suffix.lower() != ".csv":
        parser.error("统计文件扩展名须为 .csv")
    issues = vault(args.root, not (args.outline or args.openings or args.questions), args.csv,
                   show_outline=args.outline, show_openings=args.openings, show_questions=args.questions)
    if issues:
        raise SystemExit("\n".join(issues))
