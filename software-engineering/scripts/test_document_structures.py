"""Independent minimal documents and broken contracts for declared templates."""

from html import escape
from pathlib import Path
import re
import unittest
from tempfile import TemporaryDirectory

from check_templates import (
    SKILL_ROOT, check_document, check_library_links, check_project_docs, check_project_sections,
    check_structure_declaration,
)
from document_structures import STRUCTURES


def table(columns: str) -> str:
    cells = columns.split("|")
    return "| " + " | ".join(cells) + " |\n|" + "|".join("---" for _ in cells) + "|\n|" + "|".join("见契约" for _ in cells) + "|\n"


def chapter(name: str, body: str = "按既定契约执行。\n", level: int = 2) -> str:
    return "\n" + "#" * level + " " + name + "\n\n" + body


HTTP_ADDRESSES = chapter("各环境业务地址", """| 环境 | 完整业务前缀 | 访问条件 |
| --- | --- | --- |
| 沙箱 | https://api.example.org/catalog | 需测试账号 |
""", 4)
API = "# 目录 API v1\n" + chapter("接入说明", "") + chapter(
    "服务与地址", table("提供服务|协议与调用方向|接入地址组成|适用环境/版本"), 3
) + HTTP_ADDRESSES + chapter("功能模块索引", table("功能模块|子模块|API/外部消息|用途|提供方→使用方|协议与入口"), 3) + chapter(
    "公共约定", "时间统一使用 UTC。\n"
) + chapter("API", "") + chapter("目录／条目", "", 3) + chapter("GetEntry - 读取条目", """
**设计目的**：读取有权限的目录条目。
##### 请求参数
""" + table("参数|位置|类型|必填|描述|约束|示例值") + "\n##### 响应参数\n" + table(
    "字段|类型|必填/出现条件|描述|约束|示例值"
) + "\n##### 使用示例\n\n###### 示例 1：按身份读取条目\n\n**请求**\n\n```http\nGET /catalog/entries/E1 HTTP/1.1\nHost: api.example.org\nAuthorization: Bearer REDACTED\n```\n\n**响应**\n\n```http\nHTTP/1.1 200 OK\nContent-Type: application/json\n\n{\"id\":\"E1\"}\n```\n\n##### 错误响应\n无权限返回 403。\n", 4) + chapter(
    "使用方法", "首次调用先取得访问凭据，再读取条目。\n"
)

SCENARIO = "# 查询目录操作指南\n" + chapter("使用范围", table("项目|内容")) + chapter(
    "操作流程", table("步骤|负责人及操作|关键输入或上一步输出|继续条件与可观察结果")
) + chapter("结果核验", table("需确认的结果|观察入口|判定依据|后续责任方")) + chapter("相关契约", "[目录 API](api.md)。\n")

INTEGRATION = chapter("读取目录", "**设计目的**：取得目录条目。\n" + table(
    "接入方|适用版本与业务范围|启用条件|契约入口"
), 3) + chapter("交互流程与步骤", table(
    "步骤|执行方与公开操作|输入来源及必要转换|观察结果与继续条件|失败分支"
), 4)

MESSAGE = "# 目录消息协议\n" + chapter("消息类型导图", "```mermaid\nmindmap\n  root((目录消息))\n    目录服务 → 调用方\n      条目变更\n        entry.changed\n```\n") + chapter(
    "目录服务 → 调用方", ""
) + chapter("条目变更", "", 3) + chapter("entry.changed — 条目已变更", """
**发送与接收**：提交变更后通知调用方。
**载荷字段**
""" + table("字段路径|描述|类型|必填/出现条件|约束|示例值") + """
**报文示例**
```json
{
  "type": "entry.changed"
}
```
""", 4)

IMPLEMENTATION = "# 目录实施方案\n" + chapter("开工条件", "先确认配置与运行版本。\n") + chapter(
    "实施顺序", table("步骤与责任方|动作|通过条件")
) + chapter("验收与回退", table("场景|预期与证据|未通过怎么处理"))

GOALS = "# 目录优化目标\n" + chapter("问题与优化目标", "目录扫描过慢；以业务窗口内完成为目标。\n") + chapter(
    "目标承接与完成判据", table("目标|来源与决策状态|负责模块|承接设计|可观察完成判据|验收证据与缺口")
)

COMPATIBILITY = "# 目录兼容性分析\n**结论：**旧客户端可继续读取。\n" + chapter(
    "兼容性影响", table("变化项|原来|改完后|影响数据（数量与特征）|处理结论")
) + chapter("附录：比较基准与统计口径", table("项目|基准或口径"))

ADAPTATION = "# 目录服务适配设计\n" + chapter("接入关系", "**设计目的**：由业务服务读取目录。\n") + chapter(
    "参与方适配", ""
) + chapter("业务服务", "**设计目的**：消费目录查询结果。\n" + table(
    "使用场景|适配结论|调用或消息交互|关键数据映射|需要改动|失败后的可见结果|联调验收条件|契约依据"
), 3) + chapter("关键交互", "**设计目的**：同步查询得到可用条目；单步调用见 API。\n") + chapter(
    "联调边界与待决项", table("参与方|当前证据范围|未覆盖或待决问题|关闭条件|实施入口")
)

INTRODUCTION = "# 目录项目介绍\n" + chapter("项目背景与目标") + chapter(
    "使用场景", table("场景|用户操作|验证方法")
) + chapter("优势与限制") + chapter("核心概念", table("概念|含义与区别"))

OPERATIONS = "# 运行与部署\n" + "".join(chapter(name) for name in (
    "适用条件与影响", "执行前检查", "执行步骤", "结果验证", "停止与回退", "证据与验证状态",
))

ROADMAP = "# 产品路标\n" + chapter("功能清单", """| 功能 | 用户可见结果 | 当前状态 | 版本归属 | 依据与验收 |
| --- | --- | --- | --- | --- |
|查询|按名称找条目|已实现|开发版|见契约|
""") + chapter("后续计划")

NO_RELEASE = "# 版本历史\n" + chapter("当前基线", "0.2.0-SNAPSHOT\n") + chapter("正式发布", "尚未发布正式版本。\n")
HISTORY = NO_RELEASE.replace("尚未发布正式版本。", """| 版本 | 发布日期 | 主要变化 | 发布说明 |
| --- | --- | --- | --- |
| 0.1.1 | 2026-01-03 | 修复排序 | [升级](release/0.1.1.md) |
| 0.1.0 | 2026-01-01 | 支持查询 | [首版](release/0.1.0.md) |""")
RELEASE = "# 目录 0.1.0\n" + chapter("发布信息", "2026-01-01 [版本历史](../A4-版本历史.md)\n") + chapter(
    "用户可见变化"
) + chapter("升级与回退") + chapter("验证与已知限制")

TOPIC = "# 浏览器缓存\n" + chapter("问题与边界") + chapter("设计与取舍") + chapter(
    "行为规则", table("触发条件|处理方式|可观察结果")
) + chapter("失败与恢复") + chapter("验证依据")


def material_index(*names: str) -> str:
    rows = "".join(f"| [{Path(name).stem}]({name}) | 查询条件如何核对？ |\n" for name in names)
    return chapter("材料索引", "| 材料 | 解决的问题 |\n| --- | --- |\n" + rows)


RESEARCH_DIR = "C-调研/2024-02-29-按名称查询目录"
RESEARCH_FILES = ("1-调研概述.md", "2-调研过程.md", "3-实验报告.md", "reference/查询记录.md")
RESEARCH = "# 按名称查询目录 · 调研概述\n\n两个测试账号各有一条同名记录。按完整名称查询时，各自只看到了自己的记录。\n"
RESEARCH += chapter("调研问题", "按名称查询会返回其他账号的同名条目吗？\n")
RESEARCH += chapter("主要结论", "两次查询各返回一个条目，都属于发起查询的账号。\n")
RESEARCH += chapter("适用范围与局限", "样本为两个账号各自的条目，未测试共享条目。\n") + material_index(*RESEARCH_FILES[1:])
RESEARCH_PROCESS = ("# 按名称查询目录 · 调研过程\n\n两个测试账号分别按全名查询私有条目，两次都只返回本账号的记录。\n"
                    "[返回调研概述](1-调研概述.md)\n")
RESEARCH_PROCESS += chapter("研究问题与范围", "两个账号各有一条同名私有记录。按全名查询是否只返回当前账号的记录？\n")
RESEARCH_PROCESS += chapter("领域概念与相关工作", "命名空间限定名称的有效范围。"
                            "[目录规则](reference/查询记录.md)允许不同账号使用同一名称，未写明查询时如何限定范围。\n")
RESEARCH_PROCESS += chapter("研究方法与证据", "保持查询名称不变，只切换账号，按[实验记录](3-实验报告.md)核对每条结果的归属。\n")
RESEARCH_PROCESS += chapter("结果分析与局限", "两次查询都只返回当前账号的记录。共享条目的可见范围仍待验证。\n")
RESEARCH_PROCESS += chapter("来源清单", "| 来源 | 版本 | 查阅的材料 | 访问日期 | 链接 |\n"
                            "| --- | --- | --- | --- | --- |\n"
                            "| 目录服务 | 1.0 | 查询记录 | 2024-02-29 | [原文](reference/查询记录.md) |\n")
EXPERIMENT = "# 按名称查询目录 · 实验报告\n\n[返回调研概述](1-调研概述.md) · [查看调研过程](2-调研过程.md)\n"
EXPERIMENT += chapter("实验目标", "验证同名条目的可见范围。\n")
EXPERIMENT += chapter("环境与样本", "隔离环境中两个账号各有一个同名条目。\n")
EXPERIMENT += chapter("复现步骤", "分别以两个账号检索相同名称。\n")
EXPERIMENT += chapter("实验结果", "| 实验项 | 预期 | 实际 | 判定 | 证据 |\n| --- | --- | --- | --- | --- |\n"
                      "| 同名条目 | 返回本人记录 | 两次均符合 | 通过 | [样本](reference/查询记录.md) |\n")
EXPERIMENT += chapter("结论与限制", "两个账号结果符合预期，未测试共享条目。\n")
RESEARCH_DOCS = dict(zip(RESEARCH_FILES, (RESEARCH, RESEARCH_PROCESS, EXPERIMENT,
                                         "# 查询记录\n\n目录规则允许跨账号重名。账号甲、乙检索同名私有记录，各返回自己的条目。\n")))

FEATURE_TITLE = "按名称查询目录"
HOTFIX_TITLE = "修复目录查询返回其他账号条目"
FEATURE_DIR = f"D-迭代/2024-02-29-feature-{FEATURE_TITLE}"
HOTFIX_DIR = f"D-迭代/2026-01-02-hotfix-{HOTFIX_TITLE}"


def delivery_navigation(*names: str) -> str:
    questions = {"PRD": "用户想完成什么？", "技术方案": "如何实现？",
                 "测试方案": "怎样复核？", "测试报告": "结果如何？", "观察记录": "样本在哪里？"}
    rows = "| 文档 | 解决的问题 |\n| --- | --- |\n"
    for name in names:
        stage = Path(name).stem.split("-", 1)[-1]
        rows += f"| [{stage}]({name}) | {questions[stage]} |\n"
    return chapter("交付导航", rows)


def render_iteration_report(markdown: str) -> str:
    """Render only the headings, links, paragraphs and results table in these fixtures."""
    def inline(text):
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', escape(text))

    parts = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
             '<title>测试报告</title></head><body><main>']
    headers = []
    for line in markdown.splitlines():
        if line.startswith("|"):
            if re.fullmatch(r"[ |:-]+", line):
                continue
            values = [value.strip() for value in line[1:-1].split("|")]
            if not headers:
                parts.append("<table>")
                headers = values
                cells = (f"<th>{inline(text)}</th>" for text in headers)
            else:
                cells = (f'<td data-label="{escape(headers[i]) if i < len(headers) else ""}"><div>{inline(text)}</div></td>'
                         for i, text in enumerate(values))
            parts.append("<tr>" + "".join(cells) + "</tr>")
            continue
        if headers:
            parts.append("</table>")
            headers = []
        if line:
            heading = re.match(r"^(#+) (.*)", line)
            tag, text = (f"h{len(heading[1])}", heading[2]) if heading else ("p", line)
            anchor = {"h1": ' id="top"', "h2": f' id="{escape(text)}"'}.get(tag, "")
            parts.append(f"<{tag}{anchor}>{inline(text)}</{tag}>")
    if headers:
        parts.append("</table>")
    parts.append("</main></body></html>")
    return "\n".join(parts)


def delivery_details(topic, entry, design, plan, report, scenario, expected, scope, limits, problem):
    """Fixtures are independent of the production stage registry."""
    back = f"[事项入口]({entry})"
    solution = f"# {topic} · 技术方案\n\n{back}约定按场景核对结果。\n"
    solution += chapter("概述", f"{expected}。\n") + chapter("背景", "")
    solution += chapter("业务与系统背景", f"{scenario}。\n", 3) + chapter("现有能力与证据", f"{problem}。\n", 3)
    solution += chapter("目标", f"{expected}。\n") + chapter("架构", "服务端在处理请求前核对权限。\n")
    solution += chapter("模块", "") + chapter("访问控制", f"范围为{scope}。\n", 3)
    solution += chapter("设计", "**关键设计结论**\n\n"
                        "| 设计主题 | 原有缺点 | 调整方法 | 具体收益 | 详细设计 |\n"
                        "| --- | --- | --- | --- | --- |\n"
                        f"| {scenario} | {problem} | 按账号限定数据范围 | {expected} | [访问控制](#访问控制) |\n")
    test = f"# {topic} · 测试方案\n\n{back}列出本次范围。\n"
    test += chapter("测试目标与范围", f"{expected}。\n") + chapter("环境与前提", "在隔离环境准备两个测试账号。\n")
    test += chapter("调用方式", "| 被测入口 | 协议与方法 | 地址或签名 | 鉴权 |\n| --- | --- | --- | --- |\n"
                    "| 工作台 | HTTP GET | /workspace | 登录账号 |\n\n**请求示例**\n\n"
                    "```http\nGET /workspace HTTP/1.1\nAuthorization: Bearer REDACTED\n```\n")
    test += chapter("测试用例", f"{scenario}，核对两个账号各自的结果。\n")
    test += chapter("验收标准", f"{expected}。\n") + chapter("附录：测试报告", f"**汇总报告**：[测试报告]({report})\n")
    result = f"# {topic} · 测试报告\n\n{back}对应的[测试方案]({plan})已执行。\n"
    result += chapter("验证范围", "测试环境的两个账号。\n")
    result += chapter("观察结果", "| 场景 | 预期 | 实际观察 | 判定 | 证据 |\n| --- | --- | --- | --- | --- |\n"
                      f"| {scenario} | {expected} | {expected} | 通过 | [样本](reference/观察记录.md) |\n")
    result += chapter("证据与局限", f"{limits}。\n")
    return {design: solution, plan: test, report: result, "reference/观察记录.md": f"# 样本\n\n{scenario}时，{expected}。\n"}


def feature_documents(title=FEATURE_TITLE, scenario="只知道条目名称", change="输入名称即可找到对应条目",
                      scope="当前账号可见的目录条目", limits="暂不支持模糊匹配"):
    overview = f"# {title} · 调研综述\n\n{change}。\n"
    overview += chapter("调研问题", f"{scenario}，如何处理？\n") + chapter("依据与取舍", f"优先覆盖{scope}。\n")
    overview += chapter("结论与边界", f"{limits}。\n")
    overview += delivery_navigation("2-PRD.md", "3-技术方案.md", "4-测试方案.md", "5-测试报告.html", "reference/观察记录.md")
    prd = f"# {title} · PRD\n\n参见[事项入口](1-调研综述.md)。\n"
    prd += chapter("用户与问题", f"{scenario}。\n")
    prd += chapter("目标与成效", "| 目标 | 衡量方法 | 成功标准 |\n| --- | --- | --- |\n"
                   f"| {change} | 对照两个账号的结果 | 只出现本人可见的记录 |\n")
    prd += chapter("范围与取舍", f"优先覆盖{scope}，{limits}。\n")
    prd += chapter("用户流程", f"打开工作台，{change}，核对结果。\n")
    prd += chapter("需求与验收", "| 场景 | 用户可见结果 | 验收标准 |\n| --- | --- | --- |\n"
                   f"| {scenario} | {change} | 在{scope}内验证成功 |\n")
    prd += chapter("风险与待确认事项", "跨账号访问仍须按独立样本验证。\n")
    return {"1-调研综述.md": overview, "2-PRD.md": prd,
            **delivery_details(title, "1-调研综述.md", "3-技术方案.md", "4-测试方案.md", "5-测试报告.html",
                               scenario, change, scope, limits, "只能手工核对")}


def hotfix_documents():
    incident = f"# {HOTFIX_TITLE} · 现场分析报告\n\n同名条目混入了其他账号的数据。\n"
    incident += chapter("现象与影响", "在目录查询中，两个账号能看到彼此的同名条目。\n")
    incident += chapter("现场证据", "隔离环境中用两个测试账号复现。\n")
    incident += chapter("原因与边界", "按名称查询时遗漏账号条件。\n") + chapter("修复目标", "只返回本账号条目。\n")
    incident += delivery_navigation("2-技术方案.md", "3-测试方案.md", "4-测试报告.html", "reference/观察记录.md")
    return {"1-现场分析报告.md": incident,
            **delivery_details(HOTFIX_TITLE, "1-现场分析报告.md", "2-技术方案.md", "3-测试方案.md", "4-测试报告.html",
                               "查询同名条目", "只返回本账号条目", "目录查询", "已回归空结果，未测批量查询", "遗漏账号过滤")}


FEATURE = feature_documents()
HOTFIX = hotfix_documents()
DELIVERIES = ((FEATURE_DIR, FEATURE), (HOTFIX_DIR, HOTFIX))

DESIGN = chapter("概述", "目录服务提供账号范围内的条目读取。\n", 1) + chapter(
    "背景、目标与范围", "统一目录查询的身份边界。\n", 1
) + chapter("用例", "**系统用例图**\n```mermaid\nflowchart LR\n  caller --> read[读取目录]\n```\n" + table(
    "用例编号与名称|参与方、触发与前置条件|输入与身份|主流程|成功结果|关键替代和失败"
), 1) + chapter("关键概念与模型", """
**设计目的**：表达条目归属与读取边界。
**主要模型及关系总览**：账号拥有条目。
**UML 类图**
```mermaid
classDiagram
  Account --> Entry
```
""", 1) + chapter("系统边界与关键流程", "调用方按账号身份查询，目录服务返回结果。\n", 1) + chapter(
    "关键交互", "完整查询契约见 api.md。\n", 1
) + chapter("关键机制与设计决策", table("设计主题|设计结论|决策状态|关键依据（简述）|详细设计"), 1)

BASELINE = "# 目录查询基线测试\n" + chapter("验证目标与版本", "") + chapter(
    "目标与边界", "验证账号范围内的查询结果。\n", 3
) + chapter("版本与契约", "新项目尚无稳定版本；首个候选完成契约回归后建立稳定基线。\n", 3) + chapter(
    "模式与参与方", "单服务测试；替身只覆盖目录外部依赖。\n", 3
) + chapter("初始化与主流程", "") + chapter("初始化", "准备隔离账号与目录夹具。\n", 3) + chapter(
    "公共主流程", "调用查询并核对当前账号结果；十秒无响应失败。\n", 3
) + chapter("分支维度与覆盖", "初版只有同一同步路径；身份拒绝由普通回归覆盖。\n", 3) + chapter(
    "清理与恢复", "删除本轮隔离账号与条目，回读确认已移除。\n", 3
) + chapter("稳定基线场景", "**适用情况**：尚无稳定版本；首个版本通过后建立。\n") + chapter(
    "新基线场景", "**适用情况**：契约尚待确认；确认预期后新增场景定义。\n"
) + chapter("后续纳入稳定", "首个候选验证后固定版本，定义与报告分别保存。\n")

BASELINE_CASE = chapter("查询自有条目", table(
    "场景 ID|适用版本|验证边界|前置条件与维度组合|模式及参与方差异"
) + "继承公共主流程。\n\n**用例**\n" + table(
    "用例 ID|输入与构造来源|公共步骤引用及增量|固定预期与关联校验|副作用约束|执行入口与限制|清理引用及差异"
), 3)

TEST_PLAN = "# 目录查询测试方案\n" + chapter(
    "测试目标与范围", "验证当前账号仅能读取自有条目；失败原因单独记录。\n"
) + chapter(
    "环境与前提", "在隔离环境使用候选版本和固定夹具，确认目录服务就绪。\n"
) + chapter(
    "调用方式", table("被测入口|协议与方法|地址或签名|鉴权") + "\n**请求示例**\n\n```http\nGET /entries/E1 HTTP/1.1\nAuthorization: Bearer REDACTED\n```\n"
) + chapter(
    "测试用例", "用例见[目录查询测试用例表](cases.xlsx)，覆盖身份范围和空结果。\n"
) + chapter(
    "验收标准", "全部用例完成规定断言且原始运行记录可定位时验收。\n"
) + chapter(
    "附录：测试报告", "**汇总报告**：[目录查询测试报告](report.html)\n"
)

TEST_CASES = "# 目录查询测试用例\n[测试方案](plan.md)\n" + chapter(
    "用例表", table("用例 ID|分类|场景|验证特性|输入与前置|操作|预期结果")
) + chapter("分模块预期", table("用例 ID|模块|预期行为|核对依据"))


def acceptance_document() -> str:
    # This single column is intentionally localized by the public distribution.
    source = SKILL_ROOT / "references/软件工程/重构/重构验收文档模板.md"
    participant_column = re.search(r"\| 对象 \| 本次证据范围 \| ([^|]+) \| 未覆盖范围 \|", source.read_text())[1].strip()
    return "# 目录重构验收文档\n" + chapter("验收结论", table("读者问题|当前结论|影响结论的主要边界")) + chapter(
        "验收范围与运行环境", table("对象|本次证据范围|" + participant_column + "|未覆盖范围")
    ) + chapter("目标验收结果", table("目标|验收状态|已达到的业务结果|证据入口与剩余边界")) + chapter(
        "操作入口", table("操作|当前入口|可完成的范围|缺失的入口或能力")
    ) + chapter("运行历史与观测", table("要回答的问题|当前事实来源与查询键|可得到的结论|历史或关联缺口")) + chapter(
        "实际样本", "暂无真实样本；复验时从运行报告 results.md 提取请求至结果证据。\n", 3
    ) + chapter("未完成项与实现风险", table("问题与优先级|触发条件及业务影响|当前证据|关闭条件")) + chapter(
        "复验与交付条件", table("验证对象|已有结果及工件范围|未覆盖或需补验事项|完成门槛")
    ) + chapter("证据与关联文档", table("资料|证明范围|定位"))


ABLATION = "# 目录选型消融试验报告\n" + chapter(
    "试验分组", table("组别|角色|原描述|成立条件|比较对象")
) + chapter("指标对比", table("组别|正例通过|正确拒选")) + chapter(
    "主要发现", "完整信息组的正例通过次数较多。\n"
) + chapter("用例详情", table("用例 ID|输入|预期|各组结果|证据"))

FIXTURES = {
    "消融试验报告模板.md": (ABLATION, "试验分组", "比较对象"),
    "测试方案模板.md": (TEST_PLAN, "测试目标与范围", "协议与方法"),
    "测试用例表模板.md": (TEST_CASES, "用例表", "预期结果"),
    "API文档模板.md": (API, "服务与地址", "接入地址组成"),
    "API场景操作指南模板.md": (SCENARIO, "结果核验", "负责人及操作"),
    "API接入手册模板.md": (INTEGRATION, "交互流程与步骤", "启用条件"),
    "消息协议模板.md": (MESSAGE, "消息类型导图", "必填/出现条件"),
    "技术方案实施模板.md": (IMPLEMENTATION, "实施顺序", "通过条件"),
    "优化目标模板.md": (GOALS, "问题与优化目标", "可观察完成判据"),
    "兼容性分析模板.md": (COMPATIBILITY, "附录：比较基准与统计口径", "处理结论"),
    "相关服务适配设计模板.md": (ADAPTATION, "关键交互", "适配结论"),
    "项目介绍模板.md": (INTRODUCTION, "项目背景与目标", "验证方法"),
    "运行与部署模板.md": (OPERATIONS, "结果验证", None),
    "产品路标模板.md": (ROADMAP, "功能清单", "版本归属"),
    "版本历史模板.md": (HISTORY, "当前基线", "主要变化"),
    "发布说明模板.md": (RELEASE, "升级与回退", None),
    "专题设计模板.md": (TOPIC, "设计与取舍", "可观察结果"),
    "调研概述模板.md": (RESEARCH, "主要结论", "解决的问题"),
    "调研过程模板.md": (RESEARCH_PROCESS, "领域概念与相关工作", "查阅的材料"),
    "实验报告模板.md": (EXPERIMENT, "实验目标", "判定"),
    "调研综述模板.md": (FEATURE["1-调研综述.md"], "依据与取舍", "解决的问题"),
    "PRD模板.md": (FEATURE["2-PRD.md"], "用户与问题", "用户可见结果"),
    "现场分析报告模板.md": (HOTFIX["1-现场分析报告.md"], "现场证据", "解决的问题"),
    "迭代测试报告模板.md": (FEATURE["5-测试报告.html"], "验证范围", "实际观察"),
    "项目设计模板.md": (DESIGN, "用例", "成功结果"),
    "基线测试文档模板.md": (BASELINE, "公共主流程", None),
    "重构验收文档模板.md": (acceptance_document(), "目标验收结果", "验收状态"),
}


class DocumentStructuresTests(unittest.TestCase):
    def check(self, name, content):
        return check_document(content, "fixture", Path(name))

    def test_all_templates_have_independent_minimal_documents(self):
        self.assertEqual(set(FIXTURES), set(STRUCTURES))
        for name, (document, _, _) in FIXTURES.items():
            with self.subTest(template=name):
                self.assertEqual(self.check(name, document), [])

    def test_ablation_report_allows_latency_metrics_and_checks_section_order(self):
        name = "消融试验报告模板.md"
        document = ABLATION.replace("目录选型", "缓存读取").replace("正例通过", "P95 耗时（ms）").replace(
            "正确拒选", "平均每例成本（元）"
        ).replace(
            "原描述 | 成立条件", "缓存模式 | TTL"
        ).replace("完整信息组的正例通过次数较多。", "保留缓存时，读取耗时较短。")
        self.assertEqual([], self.check(name, document))
        start = document.index("## 指标对比")
        middle = document.index("## 主要发现")
        end = document.index("## 用例详情")
        reordered = document[:start] + document[middle:end] + document[start:middle] + document[end:]
        self.assertTrue(any("章序应为" in error for error in self.check(name, reordered)))

    def test_ablation_group_table_requires_distinct_factor_columns(self):
        name = "消融试验报告模板.md"
        self.assertEqual([], self.check(name, ABLATION.replace(table("组别|角色|原描述|成立条件|比较对象"),
                                                               table("组别|角色|原描述|比较对象"))))
        for columns in ("组别|角色|比较对象", "组别|角色|原描述|原描述|比较对象"):
            with self.subTest(columns=columns):
                document = ABLATION.replace(table("组别|角色|原描述|成立条件|比较对象"), table(columns))
                self.assertTrue(any("固定表头" in error for error in self.check(name, document)))

    def test_missing_required_section_is_rejected_for_every_fixed_layout(self):
        for name, (document, required, _) in FIXTURES.items():
            with self.subTest(template=name):
                changed = re.sub(r"(?m)^(#+) " + re.escape(required) + r"$", r"\1 其他内容", document)
                self.assertNotEqual(changed, document)
                self.assertTrue(self.check(name, changed))

    def test_changed_fixed_columns_are_rejected_for_every_table_layout(self):
        for name, (document, _, column) in FIXTURES.items():
            if column is None:
                continue
            with self.subTest(template=name):
                changed = document.replace(column, "说明", 1)
                self.assertNotEqual(changed, document)
                self.assertTrue(self.check(name, changed))

    def test_fixed_layouts_reject_unlisted_chapters_and_nested_sections(self):
        for name, (document, _, _) in FIXTURES.items():
            if name == "API接入手册模板.md":
                continue  # Integration guides may be embedded fragments.
            with self.subTest(template=name):
                extra = document + chapter("临时结论", "另外解释。\n")
                self.assertTrue(any("模板外章节" in error for error in self.check(name, extra)))
        nested = TEST_PLAN.replace("## 验收标准", "### 扩展验证\n\n补充结果。\n\n## 验收标准")
        self.assertTrue(any("模板外章节" in error for error in self.check("测试方案模板.md", nested)))

    def test_conditional_chapters_appendix_and_repeated_entries_are_allowed(self):
        self.assertEqual(self.check("测试方案模板.md", TEST_PLAN + chapter("附录：术语", "条目指目录记录。\n")), [])
        authenticated = API.replace("### 功能模块索引", "### 身份接入与认证\n\n调用前取得访问凭据。\n\n### 功能模块索引")
        self.assertEqual(self.check("API文档模板.md", authenticated), [])
        appendix = API + chapter("附录", "", 2) + chapter("归档场景", "按版本精确引用归档契约。\n", 3)
        self.assertEqual(self.check("API文档模板.md", appendix), [])
        extra_party = chapter("归档服务", "**设计目的**：读取归档条目。\n" + table(
            "使用场景|适配结论|调用或消息交互|关键数据映射|需要改动|失败后的可见结果|联调验收条件|契约依据"
        ), 3)
        adapted = ADAPTATION.replace("## 关键交互", extra_party + "\n## 关键交互")
        self.assertEqual(self.check("相关服务适配设计模板.md", adapted), [])

    def test_test_plan_requires_its_report_entry(self):
        for changed in (
            TEST_PLAN.replace("**汇总报告**：[目录查询测试报告](report.html)", ""),
            TEST_PLAN.replace("[目录查询测试报告](report.html)", "待补"),
        ):
            with self.subTest(document=changed):
                self.assertTrue(any("汇总报告" in error for error in self.check("测试方案模板.md", changed)))
        planned = TEST_PLAN.replace("[目录查询测试报告](report.html)", "待首轮执行后生成于 `report.html`")
        self.assertEqual(self.check("测试方案模板.md", planned), [])

    def test_test_plan_report_entry_belongs_in_appendix(self):
        body_link = TEST_PLAN.replace("## 附录：测试报告\n\n", "")
        self.assertTrue(any("附录：测试报告" in error for error in self.check("测试方案模板.md", body_link)))
        with_history = TEST_PLAN + "\n- [旧契约回归证据](previous.html)覆盖上一版接口。\n"
        self.assertEqual(self.check("测试方案模板.md", with_history), [])
        attached = TEST_PLAN.replace(
            "[目录查询测试报告](report.html)",
            '\n\n<figure view-type="Preview"><source name="report.html" token="report-token"/></figure>',
        )
        self.assertEqual(self.check("测试方案模板.md", attached), [])

    def test_report_entry_accepts_multiline_conditions_and_excludes_examples_and_history(self):
        def check(entry):
            return self.check("测试方案模板.md", TEST_PLAN.replace("[目录查询测试报告](report.html)", entry))

        for entry in ("尚未执行，首轮结束后生成报告。\n\n预定路径为 `report.html`。",
                      "预定路径为 reports/summary.html\n生成条件：集成环境验收完成。",
                      "待运行\n- **生成条件**：首轮验收后\n- **预定路径**：`report.html`",
                      '<a href="https://example.org/report.html">汇总结果</a>',
                      "本轮覆盖目录查询。\n\n[联调结果](report.html)"):
            with self.subTest(entry=entry):
                self.assertEqual(check(entry), [])
        for entry in ("`[报告](report.html)`", "待补\n\n- [旧契约回归证据](previous.html)",
                      "待补\n历史报告 [之前](old.html)", "待补\n\n[上一轮历史证据](old.html)",
                      "待补\n**历史证据**：[旧版](old.html)", "待生成 `abc`",
                      "\n```markdown\n[示例](report.html)\n```",
                      '<pre><code>[示例](report.html)</code></pre>',
                      '`<figure><source token="fake"/></figure>`'):
            with self.subTest(entry=entry):
                self.assertTrue(any("汇总报告" in error for error in check(entry)))

    def test_case_definition_requires_module_table(self):
        for changed in (TEST_CASES.split("## 分模块预期")[0], TEST_CASES.replace("核对依据", "说明")):
            self.assertTrue(self.check("测试用例表模板.md", changed))

    def test_module_expectations_match_case_ids(self):
        row = TEST_CASES.splitlines()[-1]
        for changed in (TEST_CASES + row + "\n", TEST_CASES[:-len(row)-1] + row.replace("见契约", "未知编号", 1),
                        TEST_CASES[:-len(row)-1] + row.replace("见契约", "", 1)):
            self.assertTrue(any("分模块预期" in e for e in self.check("测试用例表模板.md", changed)))

    def test_case_definition_rejects_run_records(self):
        changed = TEST_CASES + chapter("执行记录", table("用例 ID／轮次|实际结果|证据|判定"))
        self.assertTrue(any("执行记录归独立测试报告" in error
                            for error in self.check("测试用例表模板.md", changed)))

    def test_api_environment_addresses_belong_under_service_and_keep_common_table(self):
        name = "API文档模板.md"
        self.assertEqual(self.check(name, API), [])
        misplaced = API.replace(HTTP_ADDRESSES, "").replace("## 公共约定", HTTP_ADDRESSES + "## 公共约定")
        self.assertTrue(any("模板外章节" in error for error in self.check(name, misplaced)))
        missing = API.replace(table("提供服务|协议与调用方向|接入地址组成|适用环境/版本"), "")
        self.assertTrue(any("接入地址组成" in error for error in self.check(name, missing)))
        malformed = API.replace("完整业务前缀", "备注")
        self.assertTrue(any("完整业务前缀" in error for error in self.check(name, malformed)))

    def test_http_examples_require_numbered_scenarios_and_request_response(self):
        wrong_title = API.replace("示例 1：按身份读取条目", "按身份读取条目")
        self.assertTrue(any("示例标题" in error for error in self.check("API文档模板.md", wrong_title)))
        no_response = API.replace("**响应**\n\n```http\nHTTP/1.1 200 OK\nContent-Type: application/json\n\n{\"id\":\"E1\"}\n```", "**响应**")
        self.assertTrue(any("完整请求和对应响应" in error for error in self.check("API文档模板.md", no_response)))
        generic_link = re.sub(r"###### 示例 1：.*?(?=##### 错误响应)", "调用记录见 examples.md。\n\n", API, flags=re.S)
        self.assertTrue(any("缺少‘示例 N" in error for error in self.check("API文档模板.md", generic_link)))

    def test_api_error_response_is_a_peer_heading_after_the_examples(self):
        nested = API.replace("##### 错误响应", "**错误响应**\n\n这个示例返回 403。\n\n##### 错误响应", 1)
        self.assertEqual(self.check("API文档模板.md", nested), [])
        broken = API.replace("##### 错误响应", "**错误响应**", 1)
        errors = self.check("API文档模板.md", broken)
        self.assertTrue(any("缺少固定容器：错误响应" in error for error in errors), errors)
        misplaced = API.replace("##### 错误响应", "###### 错误响应", 1)
        self.assertTrue(any("模板外章节" in error for error in self.check("API文档模板.md", misplaced)))

    def test_api_operation_cannot_borrow_another_operations_contract(self):
        broken = API.replace("## 使用方法", "#### ListEntries - 列出条目\n**设计目的**：列出条目。\n\n## 使用方法")
        errors = self.check("API文档模板.md", broken)
        self.assertTrue(any("ListEntries" in error and "缺少固定容器" in error for error in errors), errors)

    def test_api_optional_message_index_has_its_own_contract(self):
        optional = chapter("消息索引", table("功能模块／子模块|消息类型|方向|协议版本／变体|独立契约位置|关联 API"))
        self.assertEqual(self.check("API文档模板.md", API + optional), [])
        self.assertTrue(self.check("API文档模板.md", API + optional.replace("独立契约位置", "备注")))

    def test_scenario_without_parameter_mapping_can_omit_that_column(self):
        compact = SCENARIO.replace(table("步骤|负责人及操作|关键输入或上一步输出|继续条件与可观察结果"), table("步骤|负责人及操作|继续条件与可观察结果"))
        self.assertEqual(self.check("API场景操作指南模板.md", compact), [])
        self.assertTrue(self.check("API场景操作指南模板.md", compact.replace("继续条件与可观察结果", "备注")))

    def test_integration_accepts_heading_offsets_and_parent_document(self):
        for level in (1, 2, 3, 4, 5):
            shifted = re.sub(r"(?m)^(#+)(?= )", lambda m: "#" * (len(m[1]) - 3 + level), INTEGRATION)
            with self.subTest(level=level):
                self.assertEqual(self.check("API接入手册模板.md", shifted), [])
        parent = API + INTEGRATION + INTEGRATION.replace("读取目录", "读取归档目录")
        self.assertEqual(self.check("API接入手册模板.md", parent), [])
        broken = parent.rsplit("#### 交互流程与步骤", 1)[0]
        self.assertTrue(any("读取归档目录缺少必需章节" in error for error in self.check("API接入手册模板.md", broken)))

    def test_api_checks_only_embedded_workflows_and_keeps_other_heading_limits(self):
        name = "API文档模板.md"
        self.assertEqual(self.check(name, API), [])
        self.assertEqual(self.check(name, API + INTEGRATION), [])
        parent = API + INTEGRATION + INTEGRATION.replace("读取目录", "读取归档目录")
        self.assertEqual(self.check(name, parent), [])
        broken = parent.rsplit("#### 交互流程与步骤", 1)[0]
        self.assertTrue(any("读取归档目录缺少必需章节" in e for e in self.check(name, broken)))
        for doc in (parent.replace("步骤 | 执行方与公开操作", "步骤 | 接口"),
                    parent + chapter("个人说明", level=4),
                    API.replace("## 使用方法", INTEGRATION + "## 使用方法"),
                    API + chapter("说明", level=3) + chapter("其他", level=4),
                    parent.replace("接入方 | 适用版本与业务范围", "主体 | 范围")):
            with self.subTest(doc=doc):
                self.assertTrue(self.check(name, doc))

    def test_integration_catches_missing_scope_and_empty_purpose(self):
        scope = table("接入方|适用版本与业务范围|启用条件|契约入口")
        for changed in (INTEGRATION.replace(scope, ""), INTEGRATION.replace("：取得目录条目。", "")):
            with self.subTest(document=changed):
                self.assertTrue(self.check("API接入手册模板.md", changed))

    def test_optional_integration_validation_does_not_require_real_run(self):
        optional = chapter("失败与恢复", table("分支标识|触发条件或观察信号|当前结果判定|接入方动作与责任方|继续或停止条件|契约依据"), 4)
        self.assertEqual(self.check("API接入手册模板.md", INTEGRATION + optional), [])
        self.assertTrue(self.check("API接入手册模板.md", INTEGRATION + optional.replace("当前结果判定", "结果")))
        validation = chapter("接入验证与真实调用记录", table("验收场景|关联步骤与执行入口|预期可观察结果|验证方式与环境|证据位置|结果与未覆盖范围"), 4)
        self.assertEqual(self.check("API接入手册模板.md", INTEGRATION + validation), [])

    def test_message_requires_each_types_payload_and_example(self):
        for changed in (MESSAGE.replace("**报文示例**", "**其他**"), MESSAGE.replace("**发送与接收**：提交变更后通知调用方。", "**发送与接收**")):
            self.assertTrue(self.check("消息协议模板.md", changed))
        second = MESSAGE + chapter("entry.removed — 条目已移除", "**发送与接收**：移除后通知。\n", 4)
        self.assertTrue(any("entry.removed" in error for error in self.check("消息协议模板.md", second)))

    def test_message_direction_in_document_title_does_not_set_chapter_level(self):
        titled = MESSAGE.replace("# 目录消息协议", "# 目录服务 → 调用方 消息协议")
        self.assertEqual(self.check("消息协议模板.md", titled), [])

    def test_message_tree_matches_direction_scene_and_type(self):
        template = "消息协议模板.md"
        for original, replacement in (
            ("目录服务 → 调用方", "调用方 → 目录服务"),
            ("      条目变更\n", ""),
            ("条目变更", "其他业务"),
            ("entry.changed", "entry.removed"),
            ("entry.changed", "entry.changed\n        entry.hidden"),
        ):
            with self.subTest(change=replacement):
                errors = self.check(template, MESSAGE.replace(original, replacement, 1))
                self.assertTrue(any("消息类型" in error for error in errors))
        board = MESSAGE.replace("```mermaid", '<whiteboard type="mermaid">').replace("```", "</whiteboard>", 1)
        self.assertEqual([], self.check(template, board.replace("目录服务 → 调用方", "目录服务→调用方", 1)))
        native = re.sub(r"```mermaid.*?```", '<whiteboard token="sample"/>', MESSAGE, flags=re.S)
        self.assertEqual([], self.check(template, native))

    def test_message_examples_match_own_type_and_allow_links(self):
        template = "消息协议模板.md"
        for language in ("json", "jsonc"):
            example = MESSAGE.replace("```json", "```" + language)
            self.assertEqual([], self.check(template, example))
            for wrong in ("entry.deleted", "<type>"):
                changed = example.replace('"entry.changed"', '"' + wrong + '"')
                self.assertTrue(any("type" in e for e in self.check(template, changed)))
        linked = MESSAGE.split("```json")[0] + "[完整报文](sample.md#change)\n"
        self.assertEqual([], self.check(template, linked))
        other = linked + '<pre lang="json"><code>{\n  "type": "entry.deleted"\n}</code></pre>\n'
        self.assertTrue(any("entry.changed" in e for e in self.check(template, other)))

    def test_message_reply_has_its_own_branch_and_example(self):
        template = "消息协议模板.md"
        reply = MESSAGE[MESSAGE.index("## 目录服务 → 调用方"):].replace("目录服务 → 调用方", "调用方 → 目录服务")
        reply = reply.replace("entry.changed", "entry.ack").replace("条目已变更", "条目变更回执").replace(
            "提交变更后通知调用方", "收到变更后回复目录服务")
        document = MESSAGE.replace("        entry.changed", "        entry.changed\n    调用方 → 目录服务\n"
                                   "      条目变更\n        entry.ack", 1) + "\n" + reply
        self.assertEqual([], self.check(template, document))
        for bad in (document.replace('"entry.ack"', '"entry.changed"'), document + "\n" + reply,
                    document.replace("        entry.ack\n", "        entry.ack\n      空场景\n")):
            self.assertTrue(self.check(template, bad))

    def test_implementation_accepts_optional_decision_without_inventory(self):
        optional = chapter("待确认事项", "发布前由部署负责人核定回退版本。\n")
        self.assertEqual(self.check("技术方案实施模板.md", IMPLEMENTATION + optional), [])

    def test_each_adaptation_party_needs_local_mapping(self):
        broken = ADAPTATION.replace("## 关键交互", "### 归档服务\n**设计目的**：读取归档条目。\n\n## 关键交互")
        self.assertTrue(any("归档服务" in error and "固定表头" in error for error in self.check("相关服务适配设计模板.md", broken)))

    def test_project_pages_keep_scenarios_but_separate_operations(self):
        example = INTRODUCTION.replace("## 优势与限制", "### 记录查询示例\n\n输入名称。\n\n## 优势与限制")
        self.assertEqual([], self.check("项目介绍模板.md", example))
        self.assertTrue(self.check("项目介绍模板.md", example + chapter("部署与运维")))
        self.assertTrue(self.check("运行与部署模板.md", OPERATIONS + chapter("结果验证")))
        self.assertTrue(self.check("运行与部署模板.md", OPERATIONS.replace("## ", "# ")))

    def test_release_index_validates_final_versions_dates_and_notes(self):
        self.assertEqual([], self.check("版本历史模板.md", NO_RELEASE))
        # 当前构建缺失时保留既有发布。程序重启是此版本修复的实际场景。
        published = HISTORY.replace("0.2.0-SNAPSHOT", "暂无开发构建。").replace(
            "修复排序", "修复服务重启后排序丢失")
        self.assertEqual([], self.check("版本历史模板.md", published))
        for old, new in (("0.1.1", "0.1.0"), ("0.1.1", "1.01.0"), ("0.1.1", "0.1.1-SNAPSHOT"),
                         ("0.1.1", "0.1"), ("release/0.1.0.md", "release/0.1.1.md"),
                         ("2026-01-03", "2025-12-20"), ("2026-01-03", "2026-02-30")):
            with self.subTest(invalid=new):
                self.assertTrue(self.check("版本历史模板.md", HISTORY.replace(old, new)))

    def test_project_links_detect_moved_docs_but_ignore_examples_and_external_references(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "B-重要设计").mkdir()
            (root / "0-索引.md").write_text("[旧目录](C-调研/2026-01-01-选型.md#结论)", encoding="utf-8")
            doc = root / "B-重要设计/B1-项目设计.md"
            doc.write_text("[旧记录](验证记录.md) [外部](https://example.org/info.md) [仓库](../../README.md) "
                           "<!-- [历史](过期.md) --> %%[草稿](废稿.md)%% \\[转义](转义.md)\n"
                           "`[示例](说明.md)`\n```markdown\n[参考](占位.md)\n```\n", encoding="utf-8")
            errors = check_library_links(root)
            self.assertEqual(2, len(errors))
            self.assertIn("选型.md", errors[0])
            self.assertIn("验证记录.md", errors[1])

    def test_project_tree_checks_navigation_and_round_trip_release_links(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "A-立项"
            notes = project / "release"
            notes.mkdir(parents=True)
            pages = {"A1-项目介绍": INTRODUCTION, "A2-运行与部署": OPERATIONS,
                     "A3-产品路标": ROADMAP, "A4-版本历史": NO_RELEASE}
            for name, doc in pages.items():
                (project / f"{name}.md").write_text(doc, encoding="utf-8")
            index = root / "0-索引.md"
            index.write_text("".join(f"[{name}](A-立项/{name}.md)\n" for name in pages), encoding="utf-8")
            self.assertEqual([], check_project_docs(root))
            (project / "A4-版本历史.md").write_text(HISTORY, encoding="utf-8")
            self.assertEqual(2, len(check_project_docs(root)))
            first = notes / "0.1.0.md"
            first.write_text(RELEASE, encoding="utf-8")
            (notes / "0.1.1.md").write_text(RELEASE.replace("0.1.0", "0.1.1"), encoding="utf-8")
            self.assertEqual([], check_project_docs(root))
            roadmap = project / "A3-产品路标.md"
            released = ROADMAP.replace("已实现|开发版|见契约", "已发布|0.1.0|[首版](release/0.1.0.md)")
            roadmap.write_text(released, encoding="utf-8")
            self.assertEqual([], check_project_docs(root))
            linked = ROADMAP.replace("已实现|开发版", "已发布|[`0.1.0`](release/0.1.0.md)")
            roadmap.write_text(linked, encoding="utf-8")
            self.assertEqual([], check_project_docs(root))
            roadmap.write_text(linked.replace("release/0.1.0", "release/0.1.1"), encoding="utf-8")
            self.assertTrue(any("已发布功能" in error for error in check_project_docs(root)))
            wrong_note = RELEASE.replace("0.1.0", "0.1.10").replace("A4-版本历史", "A3-产品路标")
            first.write_text(wrong_note, encoding="utf-8")
            (notes / "0.2.0.md").write_text(RELEASE, encoding="utf-8")
            (project / "A2-运行与部署.md").unlink()
            (project / "A3-技术架构.md").write_text(DESIGN, encoding="utf-8")
            index.write_text("`[介绍](A-立项/A1-项目介绍.md)`", encoding="utf-8")
            errors = "\n".join(check_project_docs(root))
            for message in ("标题须含版本号", "回链", "A4 已登记", "缺少立项文档", "额外正文", "未链接 A1"):
                self.assertIn(message, errors)

    def test_design_topics_and_dated_entries_need_real_rows_and_order(self):
        for template in ("专题设计模板.md", "调研概述模板.md", "调研过程模板.md", "实验报告模板.md",
                         "调研综述模板.md", "PRD模板.md",
                         "现场分析报告模板.md", "迭代测试报告模板.md"):
            with self.subTest(template=template):
                content, section, _ = FIXTURES[template]
                start = content.index(f"## {section}\n")
                end = content.index("\n## ", start)
                reordered = content[:start] + content[end:] + "\n" + content[start:end]
                self.assertTrue(self.check(template, reordered))
                # Remove the data rows, then erase a required cell in just one row.
                data = re.search(r"(?m)^\|[ |:-]+\|\n((?:\|[^\n]+\|\n)+)", content)[1]
                self.assertTrue(self.check(template, content.replace(data, "")))
                row = data.splitlines()[0]
                self.assertTrue(self.check(template, content.replace(row, re.sub(r"\|[^|]+\|$", "||", row))))

    def test_project_design_places_optional_code_navigation_inside_the_system_boundary(self):
        navigation = chapter("代码导航", table("功能模块|代码入口|核心职责|设计与契约"))
        full = DESIGN.replace("# 关键交互", navigation + "\n# 关键交互")
        full += chapter("开发与验证", "按账号范围运行查询测试。\n", 1) + chapter("引用", "目录接口契约。\n", 1)
        markdown = "# 目录项目设计\n" + re.sub(r"(?m)^(#+) ", r"#\1 ", full)
        self.assertEqual([], self.check("项目设计模板.md", markdown))
        self.assertTrue(self.check("项目设计模板.md", markdown.replace("核心职责", "备注")))
        self.assertTrue(self.check("项目设计模板.md", DESIGN + navigation))

    def check_sections(self, files, links=None):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, content in files.items():
                path = root / name
                if content is None:
                    path.mkdir(parents=True, exist_ok=True)
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.name.endswith("-测试报告.html") and content.startswith("# "):
                    content = render_iteration_report(content)
                path.write_text(content, encoding="utf-8")
            return check_project_sections(root, set(files) if links is None else links)

    def test_flat_design_pages_use_their_subjects_to_select_templates(self):
        project = {"B-重要设计/B1-项目设计.md": DESIGN}
        self.assertEqual([], self.check_sections(project))
        pages = {
            "B-重要设计/B2-浏览器缓存.md": TOPIC,
            "B-重要设计/B3-接口契约-查询.md": API,
            "B-重要设计/B4-消息协议-条目.md": MESSAGE,
            "B-重要设计/B5-消息协议.md": MESSAGE,
        }
        self.assertEqual([], self.check_sections({**project, **pages}))
        for path in pages:
            with self.subTest(path=path):
                errors = self.check_sections({**project, **pages, path: INTRODUCTION})
                self.assertTrue(any(path in error for error in errors))

    def test_design_pages_require_one_project_design_unique_numbers_and_no_subfolders(self):
        project = "B-重要设计/B1-项目设计.md"
        topic = "B-重要设计/B2-浏览器缓存.md"
        self.assertTrue(any("B1-项目设计.md" in err for err in self.check_sections({topic: TOPIC})))
        for path in ("B-重要设计/B2-排序.md", "B-重要设计/B0-排序.md", "B-重要设计/验证记录.md",
                     "B-重要设计/B4-专题设计/排序.md"):
            with self.subTest(path=path):
                self.assertTrue(self.check_sections({project: DESIGN, topic: TOPIC, path: TOPIC}))

    def test_design_guide_names_include_the_target_and_contract_suffixes_are_not_empty(self):
        for name, doc in (("接入手册", INTEGRATION), ("场景操作指南", SCENARIO),
                          ("接口契约-", API), ("消息协议-", MESSAGE)):
            with self.subTest(name=name):
                path = f"B-重要设计/B2-{name}.md"
                errors = self.check_sections({"B-重要设计/B1-项目设计.md": DESIGN, path: doc})
                self.assertTrue(any(path in error for error in errors))

    def test_design_guides_follow_their_templates_and_index(self):
        project = "B-重要设计/B1-项目设计.md"
        contract = "B-重要设计/B2-接口契约.md"
        manual = "B-重要设计/B3-接入手册-读取目录.md"
        scenario = "B-重要设计/B4-场景操作指南-组合查询.md"
        docs = {project: DESIGN, contract: API + INTEGRATION, manual: INTEGRATION, scenario: SCENARIO}
        self.assertEqual([], self.check_sections(docs))
        missing = self.check_sections(docs, set(docs) - {manual})
        self.assertTrue(any(manual in err for err in missing))
        for path, content in ((contract, API + INTEGRATION.split("#### 交互流程与步骤")[0]),
                              (manual, SCENARIO), (scenario, INTEGRATION)):
            with self.subTest(path=path):
                errors = self.check_sections({**docs, path: content})
                self.assertTrue(any(path in err for err in errors))

    def test_prd_extensions_are_optional_and_require_their_own_columns(self):
        name = "PRD模板.md"
        sample = SKILL_ROOT / "references/软件工程/文档/迭代/PRD试写示例.md"
        body = sample.read_text(encoding="utf-8")
        self.assertEqual(self.check(name, body), [])
        self.assertEqual(self.check(name, FEATURE["2-PRD.md"]), [])
        short = sample.with_name("PRD短稿示例.md").read_text(encoding="utf-8")
        self.assertEqual(self.check(name, short), [])
        for column in ("什么结果会改变判断", "对应的用户任务", "不通过的条件",
                       "优先级与推迟代价", "采用条件", "保持不变的内容", "操作后的反馈",
                       "继续或暂停的依据", "确认人及核对时机"):
            with self.subTest(column=column):
                self.assertIn("| " + column + " |", body)
                self.assertTrue(self.check(name, body.replace(column, "备注")))

    def test_prd_requires_both_success_and_acceptance_tables(self):
        body = FEATURE["2-PRD.md"]
        for field in ("衡量方法", "成功标准", "用户可见结果", "验收标准"):
            with self.subTest(field=field):
                self.assertTrue(self.check("PRD模板.md", body.replace(field, "备注")))
        for section in ("目标与成效", "范围与取舍", "用户流程", "风险与待确认事项"):
            with self.subTest(section=section):
                self.assertTrue(self.check("PRD模板.md", body.replace(f"## {section}", "## 目标与范围")))

    def check_research(self, docs, directory=RESEARCH_DIR, first="1-调研概述.md"):
        files = {f"{directory}/{name}": body for name, body in docs.items()}
        return self.check_sections(files, {f"{directory}/{first}"})

    def test_experiment_result_tables_may_be_grouped_under_subheadings(self):
        prefix, content = EXPERIMENT.split("## 实验结果")
        table, rest = content.split("## 结论与限制")
        def check(second):
            body = (prefix + "## 实验结果\n\n### 正常返回\n" + table
                    + "### 返回中断\n" + second + "## 结论与限制" + rest)
            return self.check("实验报告模板.md", body)
        self.assertEqual([], check(table.replace("同名条目", "中断")))
        for damaged in (table.replace("证据", "备注"), table.split("| 同名条目")[0],
                        table.replace("两次均符合", ""), table.replace("[样本](reference/查询记录.md)", "通过")):
            self.assertTrue(check(damaged))

    def test_experiment_uses_observations_or_explains_why_it_was_skipped(self):
        def check(result):
            return self.check("实验报告模板.md", EXPERIMENT.replace(
                "两次均符合 | 通过 | [样本](reference/查询记录.md)", result))
        self.assertFalse(check("复现 | 符合 | 首次 09:00，重试 09:00、17:00"))
        self.assertFalse(check("未获现场访问权限 | 未执行 | 仅核对历史记录"))
        self.assertTrue(check("未执行 | 未执行 | —"))
        self.assertTrue(check("两次均符合 | 通过 | **通过**"))

    def test_research_requires_three_documents_references_and_a_linked_entry(self):
        entry, process, experiment, source = RESEARCH_FILES
        self.assertEqual([], self.check_research(RESEARCH_DOCS))
        directive = RESEARCH.replace(RESEARCH.splitlines()[2], "**建议从一个条目开始。**")
        issues = self.check_research({**RESEARCH_DOCS, entry: directive})
        self.assertTrue(any("以行动建议开篇" in issue for issue in issues), issues)
        self.assertTrue(self.check_research(RESEARCH_DOCS, first=process))
        self.assertTrue(self.check_sections({f"{RESEARCH_DIR}.md": RESEARCH}))
        for invalid in (RESEARCH_DIR.replace("2024", "2025"), "C-调研/按名称查询目录",
                        "C-调研/分类/2024-02-29-按名称查询目录"):
            with self.subTest(folder=invalid):
                self.assertTrue(self.check_research(RESEARCH_DOCS, invalid))
        for name in RESEARCH_FILES:
            with self.subTest(missing=name):
                short = {path: body for path, body in RESEARCH_DOCS.items() if path != name}
                self.assertTrue(self.check_research(short))
                self.assertTrue(self.check_research({**short, "reference/": None}))
        for name in ("0-调研结论.md", "1-验证方法.md", "4-用户样本.md", "实验报告.md", "附件/查询记录.md"):
            with self.subTest(extra=name):
                self.assertTrue(self.check_research({**RESEARCH_DOCS, name: RESEARCH_DOCS[source]}))
        for name in (entry, process, experiment):
            with self.subTest(chapters=name):
                broken = re.sub(r"(?m)^## [^\n]+", "## 其他内容", RESEARCH_DOCS[name], count=1)
                errors = self.check_research({**RESEARCH_DOCS, name: broken})
                self.assertTrue(any(name in error for error in errors), errors)

    def test_research_index_orders_stages_and_links_existing_local_evidence(self):
        entry, process, experiment, source = RESEARCH_FILES
        for names in ((process, experiment), (experiment, process, source), (process, process, experiment, source),
                      (process, source), (experiment, source), (process, experiment, "reference/缺失.md"),
                      (process, experiment, "../其他目录/reference/查询记录.md"),
                      (process, experiment, "reference/../2-调研过程.md")):
            with self.subTest(targets=names):
                broken = RESEARCH[:RESEARCH.index("## 材料索引")] + material_index(*names)
                self.assertTrue(self.check_research({**RESEARCH_DOCS, entry: broken}))
        for name in (process, experiment, source):
            with self.subTest(hidden=name):
                hidden = RESEARCH.replace(f"]({name})", "]") + f"\n[旁注]({name})\n"
                self.assertTrue(self.check_research({**RESEARCH_DOCS, entry: hidden}))

    def test_research_backlinks_must_reach_the_same_study(self):
        entry, process, experiment, _ = RESEARCH_FILES
        for name, target in ((process, entry), (experiment, entry), (experiment, process)):
            template = Path(name).stem[2:] + "模板.md"
            original = RESEARCH_DOCS[name]
            local = original.replace(f"]({target})", f"](./{target}#章节)")
            self.assertEqual([], self.check(template, local))
            self.assertEqual([], self.check_research({**RESEARCH_DOCS, name: local}))
            for replacement in ("", f"(../2024-02-28-其他调研/{target})", f"(reference/{target})",
                                f"\n`[示例]({target})`", f"\n```md\n[示例]({target})\n```\n"):
                with self.subTest(document=name, target=target, replacement=replacement):
                    broken = original.replace(f"({target})", replacement)
                    for errors in (self.check(template, broken), self.check_research({**RESEARCH_DOCS, name: broken})):
                        self.assertEqual(1, len(errors), errors)
                        self.assertIn(target, errors[0])

    def check_delivery(self, directory, documents, first=None):
        files = {f"{directory}/{name}": body for name, body in documents.items()}
        links = {f"{directory}/{first or next(iter(documents))}"}
        links.update(path for path in files if path.endswith("-测试报告.html"))
        return self.check_sections(files, links)

    def test_feature_and_hotfix_are_flat_and_linked_by_their_own_entry(self):
        files, links = {}, set()
        for directory, docs in DELIVERIES:
            files.update({f"{directory}/{name}": body for name, body in docs.items()})
            front = f"{directory}/{next(iter(docs))}"
            report = next(f"{directory}/{name}" for name in docs if name.endswith("-测试报告.html"))
            links.update((front, report))
            self.assertEqual([], self.check_delivery(directory, docs))
            self.assertTrue(self.check_delivery(directory, docs, "reference/观察记录.md"))
        self.assertEqual([], self.check_sections(files, links))
        for missing in links:
            with self.subTest(missing=missing):
                errors = self.check_sections(files, links - {missing})
                self.assertTrue(any("0-索引.md" in error and missing in error for error in errors))

    def test_iteration_rejects_invalid_dates_kinds_grouping_and_legacy_layouts(self):
        for folder in ("2025-02-29-feature-按名称查询目录", "2024-02-29-FEATURE-按名称查询目录",
                       "2024-02-29-fix-按名称查询目录", "2024-02-29-按名称查询目录",
                       "feature/2024-02-29-按名称查询目录", "feature/2024-02-29-feature-按名称查询目录",
                       "2024-02-29-feature-", "2024-02-29-hotfix-按名称查询目录"):
            with self.subTest(folder=folder):
                self.assertTrue(self.check_delivery(f"D-迭代/{folder}", FEATURE))
        self.assertTrue(self.check_delivery(HOTFIX_DIR.replace("-hotfix-", "-feature-"), HOTFIX))
        legacy = {"0-迭代记录.md": "# 按名称查询目录\n" + material_index("1-验收记录.md"),
                  "1-验收记录.md": "# 验收记录\n\n只返回当前账号的条目。\n"}
        self.assertTrue(self.check_delivery(f"D-迭代/2024-02-29-{FEATURE_TITLE}", legacy))
        self.assertTrue(self.check_delivery(FEATURE_DIR, legacy))
        self.assertTrue(self.check_sections({f"{FEATURE_DIR}.md": FEATURE["1-调研综述.md"]}))

    def test_reference_is_required_even_without_attachments(self):
        for directory, docs in DELIVERIES:
            with self.subTest(directory=directory):
                bare = {name: re.sub(r"(?m)^\| \[观察记录\].*\n", "", body).replace(
                    "[样本](reference/观察记录.md)", "当时的人工记录"
                ) for name, body in docs.items() if not name.startswith("reference/")}
                self.assertTrue(self.check_delivery(directory, bare))
                self.assertTrue(self.check_delivery(directory, {**bare, "reference": "附件目录"}))
                self.assertEqual([], self.check_delivery(directory, {**bare, "reference/": None}))

    def test_iteration_requires_each_numbered_stage_in_its_own_location(self):
        for directory, docs in DELIVERIES:
            first = next(iter(docs))
            for name in docs:
                if name.startswith("reference/"):
                    continue
                with self.subTest(directory=directory, name=name):
                    rest = {n: body for n, body in docs.items() if n != name}
                    self.assertTrue(self.check_delivery(directory, rest, first))
                    self.assertTrue(self.check_delivery(directory, {**rest, f"reference/{name}": docs[name]}, first))
                    self.assertTrue(self.check_delivery(directory, {**rest, name[2:]: docs[name]}, first))
            for extra in ("6-验收记录.md", "0-迭代记录.md", "report.html", "2-实施计划.md", "附件/观察记录.md"):
                with self.subTest(directory=directory, extra=extra):
                    self.assertTrue(self.check_delivery(directory, {**docs, extra: "仅供参考。"}))

    def test_iteration_routes_each_stage_to_its_own_template(self):
        for directory, docs in DELIVERIES:
            for name, body in docs.items():
                if name.startswith("reference/"):
                    continue
                with self.subTest(directory=directory, name=name):
                    # Keep the title, navigation and links valid. Break only the first section.
                    bad = re.sub(r"(?m)^## [^\n]+", "## 其他内容", body, count=1)
                    self.assertNotEqual(body, bad)
                    self.assertTrue(self.check_delivery(directory, {**docs, name: bad}))

    def test_swapping_overview_and_incident_templates_fails_even_if_the_navigation_is_valid(self):
        for directory, docs, wrong in ((FEATURE_DIR, FEATURE, HOTFIX["1-现场分析报告.md"]),
                                       (HOTFIX_DIR, HOTFIX, FEATURE["1-调研综述.md"])):
            first = next(iter(docs))
            title, _, body = docs[first].partition("\n")
            navigation = body[body.index("## 交付导航"):]
            swapped = title + "\n" + wrong.partition("\n")[2].partition("## 交付导航")[0] + navigation
            self.assertTrue(self.check_delivery(directory, {**docs, first: swapped}))

    def test_iteration_rejects_development_stages_and_unspecified_deliverables(self):
        for title in ("首次联调", "浏览器复验", "查询响应耗时复测", "订单验收",
                      "Web端功能", "功能优化", "第二轮迭代"):
            for directory, docs in DELIVERIES:
                old = directory.rsplit("-", 1)[-1]
                renamed = {name: body.replace(old, title) for name, body in docs.items()}
                with self.subTest(title=title, directory=directory):
                    self.assertTrue(self.check_delivery(directory.replace(old, title), renamed))
            for template in ("调研综述模板.md", "PRD模板.md", "现场分析报告模板.md", "迭代测试报告模板.md"):
                with self.subTest(title=title, template=template):
                    body = re.sub(r"^# .+? · ", f"# {title} · ", FIXTURES[template][0])
                    self.assertTrue(self.check(template, body))

    def test_iteration_directory_and_all_stage_titles_must_match(self):
        for directory, docs in DELIVERIES:
            self.assertTrue(self.check_delivery(directory.rsplit("-", 1)[0] + "-导出目录条目", docs))
            for name, body in docs.items():
                if name.startswith("reference/"):
                    continue
                for bad in (re.sub(r"^# .+? · ", "# 导出目录条目 · ", body),
                            re.sub(r"^# (.+?) · .+", r"# \1 · 概要", body), "# 另一标题\n" + body):
                    with self.subTest(directory=directory, stage=name, title=bad.splitlines()[0]):
                        self.assertTrue(self.check_delivery(directory, {**docs, name: bad}))

    def test_iteration_allows_development_terms_as_the_subject_of_a_feature(self):
        for title, scenario, change, scope, limits in (
            ("导出验收记录", "归档验收结果", "可把已选记录下载为表格", "验收记录列表", "只含当前项目"),
            ("按日期导出验收记录", "归档验收结果", "可把已选记录下载为表格", "验收记录列表", "只含当前项目"),
            ("支持联调环境切换", "切换接口地址", "可选择目标环境", "调试客户端", "只开放测试环境"),
            ("为订单增加自动化测试报告导出", "核对订单用例", "可下载本次运行的报告", "订单测试页面", "仅限已结束的任务"),
            ("用 Web 页面查订单", "查询订单", "可按编号查看订单详情", "订单页面", "仅限本人订单"),
        ):
            with self.subTest(title=title):
                directory = "D-迭代/2026-01-01-feature-" + title.replace(" ", "")
                docs = feature_documents(title, scenario, change, scope, limits)
                self.assertEqual([], self.check("调研综述模板.md", docs["1-调研综述.md"]))
                self.assertEqual([], self.check_delivery(directory, docs))

    def test_research_can_examine_a_development_stage(self):
        directory = "C-调研/2026-01-01-查询响应耗时复测"
        docs = {name: body.replace("按名称查询目录", "查询响应耗时复测")
                for name, body in RESEARCH_DOCS.items()}
        self.assertEqual([], self.check_research(docs, directory))

    def test_navigation_lists_every_stage_once_in_order_and_each_stage_links_back(self):
        for directory, docs in DELIVERIES:
            first, *stages = [name for name in docs if not name.startswith("reference/")]
            home = docs[first]
            rows = [line for line in home.splitlines(keepends=True) if line.startswith("| [")]
            supporting = "| [现行设计](../../B-重要设计/B1-项目设计.md) | 当前如何查询？ |\n"
            with_design = home.replace(rows[1], supporting + rows[1])
            self.assertEqual([], self.check_delivery(directory, {**docs, first: with_design}))
            for issue, malformed in (
                ("duplicate", home.replace(rows[0], rows[0] * 2)),
                ("out of order", home.replace(rows[0] + rows[1], rows[1] + rows[0])),
            ):
                with self.subTest(directory=directory, navigation=issue):
                    self.assertNotEqual(home, malformed)
                    self.assertTrue(self.check_delivery(directory, {**docs, first: malformed}))
            for stage in stages:
                with self.subTest(directory=directory, stage=stage):
                    hidden = home.replace(f"]({stage})", "](reference/观察记录.md)") + f"\n[旁注]({stage})\n"
                    self.assertTrue(self.check_delivery(directory, {**docs, first: hidden}))
                    missing = docs[stage].replace(f"]({first})", "](reference/观察记录.md)")
                    self.assertTrue(self.check_delivery(directory, {**docs, stage: missing}))

    def test_report_and_test_plan_cross_reference_the_numbered_documents(self):
        for directory, docs in DELIVERIES:
            plan, report = [name for name in docs if not name.startswith("reference/")][-2:]
            with self.subTest(directory=directory):
                wrong = docs[plan].replace(f"]({report})", "](reference/report.html)")
                wrong = wrong.replace("## 测试目标与范围", f"[旁注]({report})\n\n## 测试目标与范围")
                self.assertEqual([], self.check("测试方案模板.md", wrong))
                self.assertTrue(self.check_delivery(directory, {**docs, plan: wrong}))
                unlinked = docs[report].replace(f"]({plan})", "](reference/观察记录.md)")
                self.assertTrue(self.check_delivery(directory, {**docs, report: unlinked}))

    def test_iteration_accepts_only_the_numbered_html_report(self):
        for directory, docs in DELIVERIES:
            name = next(path for path in docs if path.endswith("-测试报告.html"))
            legacy = name.replace(".html", ".md")
            html = render_iteration_report(docs[name])
            with self.subTest(directory=directory):
                self.assertEqual([], self.check_delivery(directory, {**docs, name: html}))
                self.assertTrue(self.check_delivery(directory, {**docs, legacy: docs[name]}))
                outdated = {path.replace(name, legacy): text.replace(name, legacy) for path, text in docs.items()}
                self.assertTrue(self.check_delivery(directory, outdated))
                for broken in (html.replace("main>", "div>"), html.replace("实际观察", "说明"),
                               "<!doctype html><html><body><main></main></body></html>"):
                    self.assertTrue(self.check_delivery(directory, {**docs, name: broken}))

    def test_iteration_report_anchors_and_mobile_cells_for_both_flows(self):
        for directory, docs in DELIVERIES:
            name = next(path for path in docs if path.endswith("-测试报告.html"))
            html = render_iteration_report(docs[name])
            for old, new, issue in (
                ('id="top"', "", "top"),
                ('id="验证范围"', 'id="范围"', "验证范围"),
                ('<h2 id="证据与局限">', '<div id="证据与局限"></div><h2>', "证据与局限"),
                ("<main>", '<main><div id="top"></div>', "top"),
                ('data-label="预期"', "", "data-label"),
                ('data-label="实际观察"', 'data-label="预期"', "data-label"),
                ('<div>通过</div>', '通过', "div"),
                ('<div>通过</div>', '<div></div>通过', "div"),
            ):
                with self.subTest(directory=directory, invalid=old):
                    self.assertIn(old, html)
                    errors = self.check_delivery(directory, {**docs, name: html.replace(old, new)})
                    self.assertTrue(any(name in e and issue in e for e in errors), errors)

    def test_iteration_report_checks_every_observation_with_nested_content(self):
        for directory, docs in DELIVERIES:
            name = next(path for path in docs if path.endswith("-测试报告.html"))
            html = render_iteration_report(docs[name])
            evidence = '<td data-label="证据"><div><p><a href="reference/观察记录.md">记录</a></p></div></td>'
            row = ('<tr><td data-label="场景"><div>重复请求</div></td>'
                   '<td data-label="预期"><div>保持不变</div></td>'
                   '<td data-label="实际观察"><div><ul><li>重复写入</li></ul></div></td>'
                   '<td data-label="判定"><div><p>失败</p></div></td>' + evidence + '</tr>')

            def check(extra):
                report = html.replace("</table>", extra + "</table>")
                return self.check_delivery(directory, {**docs, name: report})

            self.assertEqual([], check(row))
            for broken, issue in (
                (row.replace(evidence, ""), "表头 5 列，数据行 4 列"),
                (row.replace("重复写入", " "), "每列均须有内容"),
                (row.replace(">记录</a>", "><span hidden>记录</span></a>"), "每列均须有内容"),
                ('<tr><td colspan="5" data-label="场景"><div>一项</div></td></tr>', "每列均须有内容"),
                ("<tr></tr>", "缺少单元格"),
            ):
                with self.subTest(directory=directory, row=broken):
                    errors = check(broken)
                    self.assertTrue(any(name in e and issue in e for e in errors), errors)

    def test_planning_keeps_the_numbered_report_and_marks_unexecuted_scenarios(self):
        files = feature_documents()
        report = files["5-测试报告.html"].replace("已执行", "待执行")
        report = report.replace("| 输入名称即可找到对应条目 | 通过 | [样本](reference/观察记录.md) |",
                                "| 尚未执行 | 待验证 | 测试账号尚未就绪 |")
        self.assertNotIn("通过", report)
        files["5-测试报告.html"] = report
        files["1-调研综述.md"] = files["1-调研综述.md"].replace("输入名称即可找到对应条目。", "计划按名称查询，方案待评审。")
        files["reference/观察记录.md"] = "# 已有查询方式\n\n只能按条目编号查找。\n"
        self.assertEqual([], self.check_delivery(FEATURE_DIR, files))

    def test_rechecks_belong_in_reference_and_do_not_replace_the_report(self):
        for directory, docs in DELIVERIES:
            report = next(name for name in docs if name.endswith("-测试报告.html"))
            for name in ("浏览器复验.md", "2-复验记录.md"):
                with self.subTest(directory=directory, note=name):
                    note = "# 浏览器复验\n\n同一账号在桌面浏览器中得到预期结果。\n"
                    updated = docs[report] + f"\n[复验明细](reference/{name})\n"
                    files = {**docs, report: updated, f"reference/{name}": note}
                    self.assertEqual([], self.check_delivery(directory, files))
                    self.assertTrue(self.check_delivery(directory, {**docs, name: note}))
                    del files[report]
                    self.assertTrue(self.check_delivery(directory, files))

    def test_project_design_requires_a_filled_use_case_diagram_position(self):
        no_diagram = re.sub(r"\*\*系统用例图\*\*\n```mermaid.*?```\n", "", DESIGN, flags=re.S)
        self.assertTrue(any("系统用例图" in error for error in self.check("项目设计模板.md", no_diagram)))
        empty_diagram = re.sub(r"(\*\*系统用例图\*\*)\n```mermaid.*?```\n", r"\1\n", DESIGN, flags=re.S)
        self.assertTrue(any("系统用例图" in error for error in self.check("项目设计模板.md", empty_diagram)))

    def test_project_design_can_reference_unchanged_api_and_table_contracts(self):
        document = DESIGN.replace("# 关键机制与设计决策", "## API 设计\nAPI 无变更，见 [正式契约](api.md)。\n\n# 关键机制与设计决策")
        document += chapter("表设计", "表和查询无变更，完整定义见 [数据设计](data.md)。\n", 2)
        self.assertEqual(self.check("项目设计模板.md", document), [])

    def test_baseline_optional_scenarios_keep_info_and_case_contracts(self):
        populated = BASELINE.replace("## 新基线场景", BASELINE_CASE + "\n## 新基线场景")
        self.assertEqual(self.check("基线测试文档模板.md", populated), [])
        for changed in (populated.replace("固定预期与关联校验", "预期"), populated.replace("**用例**", "**执行情况**")):
            self.assertTrue(self.check("基线测试文档模板.md", changed))
        incomplete = populated.replace("## 新基线场景", chapter("查询归档条目", "继承公共主流程。\n", 3) + "\n## 新基线场景")
        self.assertTrue(any("查询归档条目" in error for error in self.check("基线测试文档模板.md", incomplete)))

    def test_baseline_retained_optional_tables_keep_fixed_columns(self):
        definition = table("业务目标|触发起点|成功终点与必要回报|范围与责任边界")
        document = BASELINE.replace("验证账号范围内的查询结果。", definition)
        self.assertEqual(self.check("基线测试文档模板.md", document), [])
        self.assertTrue(self.check("基线测试文档模板.md", document.replace("成功终点与必要回报", "预期")))
        self.assertTrue(self.check("基线测试文档模板.md", document.replace("| 业务目标 |", "| 目标 |")))

    def test_empty_required_chapter_does_not_pass(self):
        broken = GOALS.replace("目录扫描过慢；以业务窗口内完成为目标。", "")
        self.assertTrue(any("没有正文" in error for error in self.check("优化目标模板.md", broken)))

    def test_template_gate_rejects_stale_section_and_table_selectors(self):
        path = SKILL_ROOT / "references/软件工程/测试/基线测试文档模板.md"
        original = path.read_text()
        for changed in (original.replace("公共主流程\n", "通用流程\n"), original.replace("| 用例 ID |", "| 用例编号 |")):
            self.assertNotEqual(original, changed)
            self.assertTrue(check_structure_declaration(changed, path))

    def test_missing_acceptance_sample_requires_a_recovery_entry(self):
        self.assertEqual(self.check("重构验收文档模板.md", acceptance_document()), [])
        self.assertTrue(self.check("重构验收文档模板.md", acceptance_document().replace("实际样本", "其他信息")))


if __name__ == "__main__":
    unittest.main()
