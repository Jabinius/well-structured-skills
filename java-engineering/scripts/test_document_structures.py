"""Independent minimal documents and broken contracts for the other 12 templates."""

from pathlib import Path
import re
import unittest

from check_templates import SKILL_ROOT, check_document, check_structure_declaration
from document_structures import STRUCTURES


def table(columns: str) -> str:
    cells = columns.split("|")
    return "| " + " | ".join(cells) + " |\n|" + "|".join("---" for _ in cells) + "|\n|" + "|".join("见契约" for _ in cells) + "|\n"


def chapter(name: str, body: str = "按既定契约执行。\n", level: int = 2) -> str:
    return "\n" + "#" * level + " " + name + "\n\n" + body


API = "# 目录 API v1\n" + chapter("接入说明", "") + chapter(
    "服务与地址", table("提供服务|协议与调用方向|接入地址组成|适用环境/版本"), 3
) + chapter("功能模块索引", table("功能模块|子模块|API/外部消息|用途|提供方→使用方|协议与入口"), 3) + chapter(
    "公共约定", "时间统一使用 UTC。\n"
) + chapter("API", "") + chapter("目录", "", 3) + chapter("GetEntry - 读取条目", """
**设计目的**：读取有权限的目录条目。
**请求参数**
""" + table("参数|位置|类型|必填|描述|约束|示例值") + "\n**响应参数**\n" + table(
    "字段|类型|必填/出现条件|描述|约束|示例值"
) + "\n**使用示例**\n调用记录见 examples.md。\n\n**错误响应**\n无权限返回 403。\n", 4) + chapter(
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

MESSAGE = "# 目录消息协议\n" + chapter("消息类型导图", "```mermaid\nmindmap\n  root((目录消息))\n    服务到调用方\n      entry.changed\n```\n") + chapter(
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

IMPLEMENTATION = "# 目录实施方案\n" + chapter("建设、切换与恢复", "") + chapter(
    "建设与验证范围", table("目标交付|当前实现|已验证证据|剩余建设|兼容结论与适配设计"), 3
) + chapter("计划", "复核配置后部署并检查健康入口，失败恢复旧版本。\n")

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

INTRODUCTION = chapter("核心模型", "目录条目属于账号；请求只读取当前账号可见条目。\n", 1) + chapter(
    "用途与范围", table("项目事实|内容"), 1
) + chapter("功能模块", table("功能模块|子模块|职责|API 与设计入口"), 1)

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


def acceptance_document() -> str:
    # This single column is intentionally localized by the public distribution.
    source = SKILL_ROOT / "references/Java项目/重构/重构验收文档模板.md"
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


FIXTURES = {
    "API文档模板.md": (API, "服务与地址", "接入地址组成"),
    "API场景操作指南模板.md": (SCENARIO, "结果核验", "负责人及操作"),
    "API接入手册模板.md": (INTEGRATION, "交互流程与步骤", "启用条件"),
    "消息协议模板.md": (MESSAGE, "消息类型导图", "必填/出现条件"),
    "技术方案实施模板.md": (IMPLEMENTATION, "计划", "已验证证据"),
    "优化目标模板.md": (GOALS, "问题与优化目标", "可观察完成判据"),
    "兼容性分析模板.md": (COMPATIBILITY, "附录：比较基准与统计口径", "处理结论"),
    "相关服务适配设计模板.md": (ADAPTATION, "关键交互", "适配结论"),
    "项目介绍模板.md": (INTRODUCTION, None, "API 与设计入口"),
    "项目设计模板.md": (DESIGN, "用例", "成功结果"),
    "基线测试文档模板.md": (BASELINE, "公共主流程", None),
    "重构验收文档模板.md": (acceptance_document(), "目标验收结果", "验收状态"),
}


class DocumentStructuresTests(unittest.TestCase):
    def check(self, name, content):
        return check_document(content, "fixture", Path(name))

    def test_all_twelve_have_independent_minimal_documents(self):
        self.assertEqual(set(FIXTURES), set(STRUCTURES))
        for name, (document, _, _) in FIXTURES.items():
            with self.subTest(template=name):
                self.assertEqual(self.check(name, document), [])

    def test_missing_required_section_is_rejected_for_every_fixed_layout(self):
        for name, (document, required, _) in FIXTURES.items():
            if required is None:
                continue  # Project introductions explicitly allow merged headings.
            with self.subTest(template=name):
                changed = re.sub(r"(?m)^(#+) " + re.escape(required) + r"$", r"\1 其他内容", document)
                self.assertNotEqual(changed, document)
                self.assertTrue(self.check(name, changed))

    def test_changed_fixed_columns_are_rejected_for_every_table_layout(self):
        for name, (document, _, column) in FIXTURES.items():
            if column is None:
                continue  # Baseline tables are checked in the scenario test below.
            with self.subTest(template=name):
                changed = document.replace(column, "说明", 1)
                self.assertNotEqual(changed, document)
                self.assertTrue(self.check(name, changed))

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

    def test_optional_implementation_plan_uses_fixed_header(self):
        optional = chapter("实施计划", table("顺序|环境／资源|设计目的（≤100字）|非代码动作|责任方与配置来源|前置条件|验收证据|回退或恢复"), 3)
        self.assertEqual(self.check("技术方案实施模板.md", IMPLEMENTATION + optional), [])
        self.assertTrue(self.check("技术方案实施模板.md", IMPLEMENTATION + optional.replace("回退或恢复", "备注")))

    def test_each_adaptation_party_needs_local_mapping(self):
        broken = ADAPTATION.replace("## 关键交互", "### 归档服务\n**设计目的**：读取归档条目。\n\n## 关键交互")
        self.assertTrue(any("归档服务" in error and "固定表头" in error for error in self.check("相关服务适配设计模板.md", broken)))

    def test_project_introduction_allows_merged_sections(self):
        merged = INTRODUCTION.replace("# 用途与范围", "# 用途、模块与运行入口").replace("# 功能模块\n", "")
        self.assertEqual(self.check("项目介绍模板.md", merged), [])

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
        path = SKILL_ROOT / "references/Java项目/测试/基线测试文档模板.md"
        original = path.read_text()
        for changed in (original.replace("公共主流程\n", "通用流程\n"), original.replace("| 用例 ID |", "| 用例编号 |")):
            self.assertNotEqual(original, changed)
            self.assertTrue(check_structure_declaration(changed, path))

    def test_missing_acceptance_sample_requires_a_recovery_entry(self):
        self.assertEqual(self.check("重构验收文档模板.md", acceptance_document()), [])
        self.assertTrue(self.check("重构验收文档模板.md", acceptance_document().replace("实际样本", "其他信息")))


if __name__ == "__main__":
    unittest.main()
