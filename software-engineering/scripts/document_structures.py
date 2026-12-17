"""Completed-document structure declarations; column names stay in the templates.

required is relative to an existing parent (a required wildcard means at least one
entry per parent). tables selects mandatory tables by their first column;
None requires every template table, () checks retained tables without requiring any.
Conditional sections are allowed by the template skeleton, but not required.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    path: tuple[str, ...]
    required: bool = False
    tables: tuple[str, ...] | None = ()
    labels: tuple[str, ...] = ()
    omit_columns: tuple[str, ...] = ()
    additional_tables: bool = True


def section(path: str, required: bool = False, tables: tuple[str, ...] | None = (),
            labels: tuple[str, ...] = (), omit_columns: tuple[str, ...] = (),
            additional_tables: bool = True) -> Section:
    return Section(tuple(path.split(" > ")), required, tables, labels, omit_columns, additional_tables)


# Paths are exact heading names after removal of chapter numbers. * denotes a
# repeated entry; re: is used only for message direction headings.
STRUCTURES: dict[str, tuple[Section, ...]] = {
    "消融试验报告模板.md": (
        section("试验分组", True, ("组别",)),
        section("指标对比", True),
        section("主要发现", True),
        section("用例详情", True, ("用例 ID",)),
    ),
    "测试方案模板.md": (
        section("测试目标与范围", True),
        section("环境与前提", True),
        section("调用方式", True, None),
        section("测试用例", True, additional_tables=False),
        section("验收标准", True),
        section("附录：测试报告", True, labels=("汇总报告",)),
    ),
    "测试用例表模板.md": (
        section("用例表", True, None),
        section("分模块预期", True, None),
    ),
    "API文档模板.md": (
        section("接入说明", True),
        section("接入说明 > 服务与地址", True, None),
        section("接入说明 > 服务与地址 > 各环境业务地址", tables=None),
        section("接入说明 > 功能模块索引", True, None),
        section("公共约定", True),
        section("API", True),
        section("API > *", True),
        section("API > * > *", True, labels=("设计目的",)),
        section("使用方法", True),
        section("消息索引", tables=None),
        section("附录 > 复杂 API 完整调用示例", tables=None),
        section("版本记录与相关文档", tables=None),
    ),
    "API场景操作指南模板.md": (
        section("使用范围", True, None),
        section("操作流程", True, None, omit_columns=("关键输入或上一步输出",)),
        section("结果核验", True, None),
        section("相关契约", True),
        section("条件或场景选择", tables=None),
        section("故障定位", tables=None),
        section("真实调用记录", tables=None),
    ),
    "API接入手册模板.md": (
        section("*", True, None, ("设计目的",)),
        section("* > 交互流程与步骤", True, None),
        *(section("* > " + name, tables=None) for name in (
            "准备条件", "接入方式选择", "参数衔接", "验证与结束条件", "失败与恢复",
            "回调接口与事件接收",
        )),
        section("* > 接入验证与真实调用记录", tables=("验收场景",)),
        # Private/public editions use different audience names. The maintained
        # source heading is resolved by this pattern instead of a private name.
        section("* > re:客户端／.+接入", tables=None),
    ),
    "消息协议模板.md": (
        section("消息类型导图", True),
        section("公共消息格式", tables=None),
        section("re:.+→.+", True),
        section("re:.+→.+ > *", True),
        section("re:.+→.+ > * > *", True, None, ("发送与接收", "载荷字段", "报文示例")),
        section("附录：复杂消息完整示例", tables=None),
        section("参考文档", tables=None),
    ),
    "技术方案实施模板.md": (
        section("开工条件", True),
        section("实施顺序", True, None),
        section("验收与回退", True, None),
        section("待确认事项"),
    ),
    "优化目标模板.md": (
        section("问题与优化目标", True),
        section("目标承接与完成判据", True, None),
        section("待决问题", tables=None),
    ),
    "兼容性分析模板.md": (
        section("兼容性影响", True, None),
        section("附录：比较基准与统计口径", True, None),
        section("待决定事项", tables=None),
    ),
    "相关服务适配设计模板.md": (
        section("接入关系", True, labels=("设计目的",)),
        section("参与方适配", True),
        section("参与方适配 > *", True, None, ("设计目的",)),
        section("关键交互", True, labels=("设计目的",)),
        section("联调边界与待决项", True, None),
    ),
    "项目介绍模板.md": (
        section("项目背景与目标", True),
        section("使用场景", True, None),
        section("优势与限制", True),
        section("核心概念", True, None),
    ),
    "运行与部署模板.md": (
        section("适用条件与影响", True),
        section("执行前检查", True),
        section("执行步骤", True),
        section("结果验证", True),
        section("停止与回退", True),
        section("证据与验证状态", True),
    ),
    "产品路标模板.md": (
        section("功能清单", True, None),
        section("后续计划", True),
    ),
    "版本历史模板.md": (
        section("当前基线", True),
        section("正式发布", True, additional_tables=False),
    ),
    "发布说明模板.md": (
        section("发布信息", True),
        section("用户可见变化", True),
        section("升级与回退", True),
        section("验证与已知限制", True),
    ),
    "专题设计模板.md": (
        section("问题与边界", True),
        section("设计与取舍", True),
        section("行为规则", True, None),
        section("失败与恢复", True),
        section("验证依据", True),
    ),
    "调研综述模板.md": (
        section("调研问题", True),
        section("依据与取舍", True),
        section("结论与边界", True),
        section("交付导航", True, None),
    ),
    "PRD模板.md": (
        section("用户与问题", True),
        section("问题依据与假设", False, None),
        section("目标与成效", True, None),
        section("用户故事与优先级", False, None),
        section("范围与取舍", True),
        section("产品方案比较", False, None),
        section("本轮产品能力", False, None),
        section("产品规则与权限", False, None),
        section("用户流程", True),
        section("交互与内容", False, None),
        section("质量要求", False, None),
        section("需求与验收", True, None),
        section("启用与效果复核", False, None),
        section("风险与待确认事项", True),
        section("决策与依赖", False, None),
    ),
    "现场分析报告模板.md": (
        section("现象与影响", True),
        section("现场证据", True),
        section("原因与边界", True),
        section("修复目标", True),
        section("交付导航", True, None),
    ),
    "迭代测试报告模板.md": (
        section("验证范围", True),
        section("观察结果", True, None),
        section("证据与局限", True),
    ),
    "调研过程模板.md": (
        section("研究问题与范围", True),
        section("领域概念与相关工作", True),
        section("研究方法与证据", True),
        section("方案对比", tables=None),
        section("结果分析与局限", True),
        section("来源清单", True, None),
    ),
    "实验报告模板.md": (
        section("实验目标", True),
        section("环境与样本", True),
        section("复现步骤", True),
        section("实验结果", True, None),
        section("结论与限制", True),
    ),
    "调研概述模板.md": (
        section("调研问题", True),
        section("主要结论", True),
        section("适用范围与局限", True),
        section("材料索引", True, None),
    ),
    "项目设计模板.md": (
        section("概述", True),
        section("背景、目标与范围", True),
        section("用例", True, None, ("系统用例图",)),
        section("关键概念与模型", True, labels=("设计目的", "主要模型及关系总览", "UML 类图")),
        section("关键概念与模型 > *", labels=(
            "设计目的", "定义与责任", "业务身份与作用域", "组成与核心属性", "关系与生命周期", "详细定义",
        )),
        section("系统边界与关键流程", True),
        section("系统边界与关键流程 > 代码导航", tables=None),
        section("开发与验证"),
        section("关键交互", True),
        section("关键机制与设计决策", True, None),
        section("系统边界与关键流程 > 流程设计 > *", tables=None),
        section("关键交互 > 外部依赖设计", tables=None),
        # No-change summaries may only link the detailed contract, without a diff.
        section("关键交互 > API 设计"),
        section("关键机制与设计决策 > 表设计"),
    ),
    "基线测试文档模板.md": (
        section("验证目标与版本", True),
        *(section("验证目标与版本 > " + name, True, additional_tables=False) for name in ("目标与边界", "版本与契约", "模式与参与方")),
        section("初始化与主流程", True),
        *(section("初始化与主流程 > " + name, True, additional_tables=False) for name in ("初始化", "公共主流程", "分支维度与覆盖", "清理与恢复")),
        section("稳定基线场景", True, labels=("适用情况",)),
        section("稳定基线场景 > *", tables=("场景 ID", "用例 ID"), labels=("用例",)),
        section("新基线场景", True, labels=("适用情况",)),
        section("新基线场景 > *", tables=("场景 ID", "用例 ID"), labels=("用例",)),
        section("后续纳入稳定", True),
        section("后续纳入稳定 > 纳入条件与旧用法保留", additional_tables=False),
        section("后续纳入稳定 > 定义维护与独立报告约定", additional_tables=False),
    ),
    "重构验收文档模板.md": (
        *(section(name, True, None) for name in (
            "验收结论", "验收范围与运行环境", "目标验收结果", "操作入口",
            "运行历史与观测", "未完成项与实现风险", "复验与交付条件", "证据与关联文档",
        )),
        # Missing real samples must be described with a concrete evidence entry.
        section("运行历史与观测 > 实际样本", True),
    ),
}

MANUAL_BOUNDARIES = {
    "消息协议模板.md": "内联导图按方向、场景与 type 核对。外部画板须回读原生节点，另核对短例、链接和实际契约。",
    "版本历史模板.md": "分别核实开发基线与正式发布，人工核对版本、日期、交付范围及证据缺口。",
    "API接入手册模板.md": "按含适用信息或工作流固定小节的接入目标定位片段；其余目标是否遗漏、条件小节是否适用须人工核对。",
    "基线测试文档模板.md": "不适用表格可删；原因、建立条件、场景覆盖及预期来源须人工核对。",
}

# An integration fragment may be embedded among unrelated API chapters.
FLEXIBLE_HEADING_TEMPLATES = frozenset({"API接入手册模板.md"})
