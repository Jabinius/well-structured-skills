"""Completed-document structure declarations; column names stay in the templates.

required is relative to an existing parent (a required wildcard means at least one
entry per parent). tables selects mandatory tables by their first column;
None requires every template table, () checks retained tables without requiring any.
Unlisted conditional sections are intentionally not required.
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
    "API文档模板.md": (
        section("接入说明", True),
        section("接入说明 > 服务与地址", True, None),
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
        section("建设、切换与恢复", True),
        section("建设、切换与恢复 > 建设与验证范围", True, None),
        section("计划", True),
        *(section("清单 > " + name, tables=None) for name in (
            "资产清单", "外部依赖清单", "交互定义清单", "系统定义清单", "配套测试文档",
        )),
        section("建设、切换与恢复 > 切换与恢复步骤", tables=None),
        section("建设、切换与恢复 > 环境变量迁移与新环境配置", tables=None),
        section("计划 > 代码变更计划", tables=None),
        section("计划 > 实施计划", tables=None),
        section("计划 > 发布计划", labels=("设计目的",)),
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
    # The guide permits merging short sections and deleting absent capabilities.
    # Only retained standard headings have a machine-checkable table contract.
    "项目介绍模板.md": (
        section("核心模型"),
        section("用途与范围", tables=None),
        section("功能模块", tables=None),
        section("功能模块 > * > *", tables=None),
        section("运行结构与依赖", tables=None),
        section("开发与本地运行 > 准备依赖与配置", tables=None),
        section("术语表", tables=None),
        section("相关文档", tables=None),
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
    "项目介绍模板.md": "项目介绍允许合并或删减章节；自动检查仅覆盖保留的标准章节表头，核心事实及合并后的覆盖须人工核对。",
    "API接入手册模板.md": "按含适用信息或工作流固定小节的接入目标定位片段；其余目标是否遗漏、条件小节是否适用须人工核对。",
    "基线测试文档模板.md": "不适用表格可删；原因、建立条件、场景覆盖及预期来源须人工核对。",
}
