"""Regression tests for the template catalog and project-change documents."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check_templates import (
    SKILL_ROOT, check_document, check_template, project_change_design_sections,
)


TEMPLATE = Path("项目变更方案模板.md")
DESIGN = """# 概述
# 背景
## 业务与系统背景
## 现有能力与证据
# 目标
# 架构
# 模块
## 账号管理
# 设计

**关键设计结论**

| 设计主题 | 原有缺点 | 调整方法 | 具体收益 | 详细设计 |
|-|-|-|-|-|
|查询|列表查询缺少身份过滤|复用账号索引过滤|减少全表读取|[API 设计](#api-设计)|

## API 设计
### 账号管理
#### GetResource - 读取资源

**设计目的**：返回账号可访问的资源。
"""
HTTP = """
**请求参数**

| 参数 | 位置 | 类型 | 必填 | 描述 | 约束 | 示例值 |
|-|-|-|-|-|-|-|
| id | path | string | 是 | 资源标识 | 非空 | |

**响应参数**

| 字段 | 类型 | 必填/出现条件 | 描述 | 约束 | 示例值 |
|-|-|-|-|-|-|
| id | string | 200 | 资源标识 | 非空 | |

**使用示例**

暂无可追溯的调用记录。

**错误响应**

权限不足返回 403。
"""
TABLE = """
## 表设计

**逐查询计划**

| 所属模块与查询入口 | SQL 与关键参数 | 涉及表、条件与排序 | 预期索引 | 执行计划与实际命中索引 | 读行或锁定范围 | 结论与证据 |
|-|-|-|-|-|-|-|
| 账号管理，读取账号 | SELECT account_id FROM user_account WHERE account_id = ? | user_account，按身份过滤 | PRIMARY | EXPLAIN 命中 PRIMARY | 一行 | 符合，计划见记录 |

### 账号管理
#### user_account

**设计目的**：保存账号身份。

| 设计项 | 本次设计 |
|-|-|
| 保存事实 | 账号身份 |

| 字段 | 描述 | 数据库类型 | 可空与默认值 | 数据库结构约束 | 业务校验与失败处理 | 来源与写入方 | 模型映射 |
|-|-|-|-|-|-|-|-|
| account_id | 账号身份 | VARCHAR(64) | 非空 | 主键、长度 | 入参校验，失败返回参数错误 | 创建账号操作 | Account |

| 键/索引名 | 类型 | 列及顺序 | 保护的不变量或支撑的查询 | 查询过滤/排序形状 | 规模与批量依据 |
|-|-|-|-|-|-|
| PRIMARY | 主键 | account_id | 按身份读取 | WHERE account_id | 按实际容量核定 |

| 保留与清理 | DDL/初始化/增量迁移 | 兼容与回滚边界 | 验收证据 |
|-|-|-|-|
| 按项目策略 | 增加表 | 旧版兼容 | Schema 核对 |
"""
EXTERNAL_DEPENDENCY = """
## 外部依赖设计

| 依赖与用途 | 提供方 | 复用结论与依据 | 现状与缺口 | 本方改动 | 对方配合 | 就绪条件 |
|-|-|-|-|-|-|-|
| 账号目录查询 | 目录服务 | 直接复用，按账号身份查询 | 已提供查询 | 调用现有接口 | 无 | 联调确认返回值 |

### 账号目录查询

**协作结论**：复用目录服务现有查询能力。

**契约与交接**：按账号身份查询，返回账号基本信息。

**状态与失败**：空结果表示账号不存在；超时结束本次查询并交调用方重试。

**联调与发布**：验证正常、空结果与超时，目录接口就绪后发布。
"""
QUERY_ONLY = """
## 表设计

**逐查询计划**

| 所属模块与查询入口 | SQL 与关键参数 | 涉及表、条件与排序 | 预期索引 | 执行计划与实际命中索引 | 读行或锁定范围 | 结论与证据 |
|-|-|-|-|-|-|-|
| 账号管理，列表查询 | SELECT id FROM user_account WHERE owner_id = ? | user_account，按 owner_id 过滤 | idx_owner | EXPLAIN 命中 idx_owner | 预估 10 行 | 符合，执行计划见证据 |

表结构无变更，无 DDL。
"""
NORMATIVE = """# 资源事件规范
## 目的与适用范围
适用于资源事件。
## 通用规则
资源身份必须明确。
## 类型与字段规范
| 字段路径 | 描述 | 数据类型 | 必填/出现条件 | 约束 | 示例值 |
|-|-|-|-|-|-|
| resource_id | 标识资源。 | string | 必填 | 非空 | resource-001 |
## 符合性检查
| 检查项 | 输入/操作 | 预期结果 | 检查方法 |
|-|-|-|-|
| 身份 | 查询事件 | 返回资源身份 | 检查字段 |
## 依据与实施边界
| 规则范围 | 依据与定位 | 支撑内容 | 当前状态 |
|-|-|-|-|
| 资源事件 | 已确认契约 | 身份定义 | 待验证 |
"""
RESEARCH = """# 账号方案调研
## 结论
保留当前实现，验证批量入口。
## 现状
### 职责与流程
| 场景 | 触发条件 | 参与模块与职责 | 当前行为与结果 |
|-|-|-|-|
| 批量查询 | 用户提交请求 | 账号服务检索 | 返回账号列表 |
### 关键发现
| 发现 | 事实与证据 | 对方案的影响 |
|-|-|-|
| 查询已实现 | 代码入口 | 可复用现有流程 |
## 方案
### 推荐方案
复用现有查询入口。
### 变化与影响
| 对象 | 当前职责与行为 | 目标职责与行为 | 影响与处理 |
|-|-|-|-|
| 账号服务 | 单条查询 | 批量查询 | 验证容量 |
## 验证
| 验证项 | 验证方法 | 通过条件 | 未通过的影响 |
|-|-|-|-|
| 容量 | 压测 | 满足目标量 | 调整方案 |
"""
REPORT = """# 账号回归测试报告
## 结论
本轮通过，可进入后续验证。
## 范围
| 运行编号 | 执行时间 | 环境 | 测试模式 | 实际服务版本与 Mock 身份 | 数据前提 | 执行入口 |
|-|-|-|-|-|-|-|
| run-01 | 2026-11-30 10:00 | 本地 | 回归 | account@abc，无 Mock | 测试账号已创建 | make test |

| 验证对象 | 实际参与方 | 入口与终点 | 未覆盖范围 |
|-|-|-|-|
| 查询账号 | 账号服务 | HTTP 至数据库结果 | 真实网关 |
## 结果
### 执行汇总
| 场景组 | 通过 | 失败 | 跳过 | 未运行 | 结论 | 证据 |
|-|-|-|-|-|-|-|
| 账号查询 | 1 | 0 | 0 | 0 | 通过 | report.json |
## 问题
本轮无问题。
"""


class CheckTemplatesTests(unittest.TestCase):
    def check(self, markdown: str, urls: tuple[str, ...] = ()) -> list[str]:
        return check_document(markdown, "fixture", TEMPLATE, urls)

    def test_native_underlining_is_not_a_placeholder(self):
        self.assertEqual(check_document("<u>账户</u>按身份查询。", "fixture"), [])
        errors = check_document("<account_id>按身份查询。", "fixture")
        self.assertTrue(any("成品遗留 <变量名> 占位符" in error for error in errors), errors)

    def test_architecture_follows_goals_before_modules(self):
        valid = DESIGN + HTTP
        self.assertEqual(self.check(valid), [])
        missing = valid.replace("# 架构\n", "")
        misplaced = valid.replace("# 目标\n# 架构", "# 架构\n# 目标")
        for document in (missing, misplaced):
            self.assertTrue(any("一级章节须按" in error for error in self.check(document)))

    def test_operation_name_requires_containers(self):
        errors = self.check(DESIGN)
        self.assertTrue(any("缺少固定容器" in error for error in errors), errors)
        self.assertEqual(self.check(DESIGN + HTTP), [])

    def test_message_design_is_an_allowed_section(self):
        markdown = DESIGN.replace("## API 设计", "## 消息设计\n\n按方向和业务场景列出消息契约。\n\n## API 设计") + HTTP
        self.assertEqual(self.check(markdown), [])

    def test_external_dependency_is_allowed_and_requires_reuse_conclusion(self):
        valid = DESIGN.replace("## API 设计", EXTERNAL_DEPENDENCY + "\n## API 设计") + HTTP
        self.assertIn("外部依赖设计", project_change_design_sections())
        self.assertEqual(self.check(valid), [])
        wrong_header = valid.replace("复用结论与依据", "备注")
        self.assertTrue(any("外部依赖设计缺少固定表头" in error for error in self.check(wrong_header)))
        extra = valid.replace("## 外部依赖设计", "## 临时补充设计\n\n无。\n\n## 外部依赖设计")
        self.assertTrue(any("模板外二级章节" in error for error in self.check(extra)))

    def test_external_dependency_list_requires_each_detail_and_nonempty_labels(self):
        for change in (
            EXTERNAL_DEPENDENCY.split("### 账号目录查询")[0],
            EXTERNAL_DEPENDENCY.replace("**状态与失败**：空结果表示账号不存在；超时结束本次查询并交调用方重试。", "**状态与失败**"),
            EXTERNAL_DEPENDENCY.replace("**联调与发布**", "**备注**"),
        ):
            with self.subTest(dependency=change):
                errors = self.check(DESIGN.replace("## API 设计", change + "\n## API 设计") + HTTP)
                self.assertTrue(any("外部依赖“账号目录查询”" in error for error in errors), errors)
        extra_row = EXTERNAL_DEPENDENCY.replace("| 无 | 联调确认返回值 |", "| 无 | 联调确认返回值 |\n| 权限查询 | 权限服务 | 复用 | 已有 | 调用 | 无 | 联调 |")
        errors = self.check(DESIGN.replace("## API 设计", extra_row + "\n## API 设计") + HTTP)
        self.assertTrue(any("权限查询”缺少同名逐项结构" in error for error in errors), errors)

    def test_query_only_change_has_a_global_plan_without_table_ddl(self):
        valid = DESIGN + HTTP + QUERY_ONLY
        self.assertEqual(self.check(valid), [])
        wrong_header = valid.replace("执行计划与实际命中索引", "执行情况")
        self.assertTrue(any("逐查询计划须位于表设计章开头" in error for error in self.check(wrong_header)))
        nested = valid.replace("**逐查询计划**", "### 账号管理\n\n**逐查询计划**")
        self.assertTrue(any("逐查询计划须位于表设计章开头" in error for error in self.check(nested)))
        duplicate = valid + "\n### 账号管理\n" + QUERY_ONLY.split("**逐查询计划**", 1)[1].split("表结构无变更", 1)[0]
        self.assertTrue(any("逐查询计划须集中维护一次" in error for error in self.check(duplicate)))

    def test_query_plan_cannot_be_omitted_or_reduced_to_an_empty_table(self):
        missing = "\n## 表设计\n\n调整列表查询过滤条件，表结构无变更，无 DDL。\n"
        self.assertTrue(any("逐查询计划须位于" in error for error in self.check(DESIGN + HTTP + missing)))
        empty = "\n".join(line for line in QUERY_ONLY.splitlines() if not line.startswith("| 账号管理，"))
        self.assertTrue(any("逐查询计划缺少查询记录" in error for error in self.check(DESIGN + HTTP + empty)))
        empty_sql = QUERY_ONLY.replace("SELECT id FROM user_account WHERE owner_id = ?", "")
        self.assertTrue(any("SQL 与关键参数不能为空" in error for error in self.check(DESIGN + HTTP + empty_sql)))
        no_queries = "\n## 表设计\n\n无适用查询：删除已停用表，已核对全部入口无读写引用。\n"
        self.assertEqual(self.check(DESIGN + HTTP + no_queries), [])

    def test_table_design_separates_structure_from_business_validation(self):
        self.assertEqual(self.check(DESIGN + HTTP + TABLE), [])
        merged = TABLE.replace("数据库结构约束 | 业务校验与失败处理", "单表约束与业务校验")
        merged = merged.replace("|-|-|-|-|-|-|-|-|", "|-|-|-|-|-|-|-|", 1)
        merged = merged.replace("主键、长度 | 入参校验，失败返回参数错误", "主键、长度；入参校验，失败返回参数错误")
        errors = self.check(DESIGN + HTTP + merged)
        self.assertTrue(any("缺少模板表头" in error for error in errors), errors)

    def test_all_templates_pass_the_cli_check(self):
        result = subprocess.run(
            [sys.executable, str(SKILL_ROOT / "scripts" / "check_templates.py")],
            cwd=SKILL_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_main_templates_require_api_and_table_diff_skeletons(self):
        for name in ("项目设计模板.md", "项目变更方案模板.md"):
            source = SKILL_ROOT / "references" / "Java项目" / "文档" / name
            content = source.read_text(encoding="utf-8")
            for section in ("API 设计", "表设计"):
                with self.subTest(template=name, section=section):
                    section_start = content.index(f"## {section}\n")
                    header_start = content.index("| 对象 |", section_start)
                    header_end = content.index("\n", header_start) + 1
                    with tempfile.TemporaryDirectory() as temporary:
                        candidate = Path(temporary) / name
                        candidate.write_text(content[:header_start] + content[header_end:], encoding="utf-8")
                        errors = check_template(candidate)
                    self.assertTrue(any(f"{section}缺少 API／表变更差异表骨架" in error for error in errors), errors)

    def test_project_design_template_preserves_use_case_diagram_before_table(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "项目设计模板.md"
        content = source.read_text(encoding="utf-8")
        for broken in (
            content.replace("<use_case_diagram>", ""),
            content.replace("<use_case_diagram>", "").replace("# 关键概念与模型", "<use_case_diagram>\n\n# 关键概念与模型"),
        ):
            with self.subTest(document=broken), tempfile.TemporaryDirectory() as temporary:
                candidate = Path(temporary) / source.name
                candidate.write_text(broken, encoding="utf-8")
                self.assertTrue(any("系统用例图图位" in error for error in check_template(candidate)))

    def test_change_template_requires_index_and_query_evidence_tables(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "项目变更方案模板.md"
        content = source.read_text(encoding="utf-8")
        for label, old, new in (
            ("索引清单", "| 键/索引名 | 类型 | 列及顺序 |", "| 键名 | 类型 | 列及顺序 |"),
            ("逐查询计划", "| 所属模块与查询入口 | SQL 与关键参数 |", "| 查询入口 | SQL 与关键参数 |"),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                candidate = Path(temporary) / source.name
                candidate.write_text(content.replace(old, new, 1), encoding="utf-8")
                errors = check_template(candidate)
            self.assertTrue(any(f"表设计缺少{label}固定表头" in error for error in errors), errors)

    def test_template_guidance_must_precede_the_product_skeleton(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "API文档模板.md"
        lines = source.read_text(encoding="utf-8").splitlines()
        first_heading = next(index for index, line in enumerate(lines) if line.startswith("# "))
        lines.insert(first_heading + 1, "> 模板说明：这段说明误入成品骨架。")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text("\n".join(lines) + "\n", encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("模板说明须集中在首个一级标题之前" in error for error in errors), errors)

    def test_implementation_lists_keep_their_fixed_columns(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "技术方案实施模板.md"
        content = source.read_text(encoding="utf-8")
        self.assertEqual(check_template(source), [])
        broken = content.replace("| 资源名称 | 用途／设计目的 | 环境 |", "| 资源名称 | 用途 | 环境 |", 1)
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("资产清单缺少固定表头" in error for error in errors), errors)

    def test_api_scenario_template_uses_a_fillable_product_title(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "API场景操作指南模板.md"
        content = source.read_text(encoding="utf-8")
        self.assertEqual(check_template(source), [])
        broken = content.replace("# <业务场景名称>操作指南", "# API 场景操作指南模板", 1)
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("成品标题须为" in error for error in errors), errors)

    def test_normative_document_checks_structure_and_scalar_examples(self):
        template = Path("规范类文档模板.md")
        self.assertEqual(check_document(NORMATIVE, "fixture", template), [])
        bad = NORMATIVE.replace("| resource-001 |", "| `resource-001`（格式示意） |", 1)
        self.assertNotEqual(bad, NORMATIVE, "非法示例值替换未生效")
        bad = bad.replace("| 规则范围 | 依据与定位 | 支撑内容 | 当前状态 |", "| 范围 | 依据与定位 | 支撑内容 | 当前状态 |")
        errors = check_document(bad, "fixture", template)
        self.assertTrue(any("示例值只填标量值本身" in error for error in errors), errors)
        self.assertTrue(any("依据与实施边界”表头" in error for error in errors), errors)

    def test_normative_template_rejects_field_header_drift(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "规范类文档模板.md"
        content = source.read_text(encoding="utf-8")
        broken = content.replace("| 规则范围 | 依据与定位 | 支撑内容 | 当前状态 |", "| 范围 | 依据与定位 | 支撑内容 | 当前状态 |")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("规范类文档模板缺少固定表头" in error for error in errors), errors)

    def test_research_report_allow_inapplicable_conditional_sections_to_be_removed(self):
        self.assertEqual(check_document(RESEARCH, "research", Path("方案调研模板.md")), [])
        self.assertEqual(check_document(REPORT, "report", Path("测试报告模板.md")), [])

    def test_research_comparison_requires_its_fixed_header_when_present(self):
        broken = RESEARCH.replace("### 变化与影响", "### 方案对比\n\n| 方案 | 成本 |\n|-|-|\n| 当前方案 | 低 |\n\n### 变化与影响")
        errors = check_document(broken, "research", Path("方案调研模板.md"))
        self.assertTrue(any("方案对比”固定表头" in error for error in errors), errors)

    def test_research_template_rejects_missing_scene_header(self):
        source = SKILL_ROOT / "references" / "Java项目" / "文档" / "方案调研模板.md"
        content = source.read_text(encoding="utf-8")
        broken = content.replace("| 场景 | 触发条件 | 参与模块与职责 | 当前行为与结果 |", "| 场景 | 触发条件 | 当前行为与结果 |")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("职责与流程”固定表头" in error for error in errors), errors)

    def test_report_rejects_missing_run_metadata_and_wrong_replay_header(self):
        missing_metadata = REPORT.replace("| 运行编号 | 执行时间 | 环境 | 测试模式 | 实际服务版本与 Mock 身份 | 数据前提 | 执行入口 |", "| 运行编号 | 时间 | 环境 | 测试模式 | 实际服务版本与 Mock 身份 | 数据前提 | 执行入口 |")
        errors = check_document(missing_metadata, "report", Path("测试报告模板.md"))
        self.assertTrue(any("范围”缺少固定表头" in error for error in errors), errors)
        with_replay = REPORT.replace("## 结果", "### 流量回放输入\n\n| 输入来源 | 时间窗口 | 数量 | 回放数量 | 处理规则 |\n|-|-|-|-|-|\n| 日志 | 一小时 | 100 | 10 | 去重 |\n\n## 结果")
        errors = check_document(with_replay, "report", Path("测试报告模板.md"))
        self.assertTrue(any("流量回放输入”固定表头" in error for error in errors), errors)

    def test_report_evidence_gap_requires_problem_row(self):
        report_with_gap = REPORT.replace("本轮无问题。", "业务测试：本轮无问题。原始证据尚未取得，需补证。")
        errors = check_document(report_with_gap, "report", Path("测试报告模板.md"))
        self.assertTrue(any("问题”缺少固定表头" in error for error in errors), errors)

    def test_report_template_rejects_missing_run_metadata_skeleton(self):
        source = SKILL_ROOT / "references" / "Java项目" / "测试" / "测试报告模板.md"
        content = source.read_text(encoding="utf-8")
        broken = content.replace("| 运行编号 | 执行时间 | 环境 | 测试模式 | 实际服务版本与 Mock 身份 | 数据前提 | 执行入口 |", "| 运行编号 | 时间 | 环境 | 测试模式 | 实际服务版本与 Mock 身份 | 数据前提 | 执行入口 |")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("范围”缺少固定表头" in error for error in errors), errors)

    def test_request_table_must_be_in_request_container(self):
        header = "| 参数 | 位置 | 类型 | 必填 | 描述 | 约束 | 示例值 |"
        payload = HTTP.replace("**请求参数**", "**请求参数**\n待补参数。", 1)
        start = payload.index(header)
        end = payload.index("**响应参数**")
        request_table = payload[start:end]
        payload = payload[:start] + payload[end:] + request_table
        errors = self.check(DESIGN + payload)
        self.assertTrue(any("缺少请求参数固定表头" in error for error in errors), errors)

    def test_http_without_body_or_params(self):
        payload = """
**请求参数**

无业务参数，沿用[公共请求头](#公共约定)。

**响应参数**

204 表示删除完成，无响应体。

**使用示例**

暂无可追溯调用记录。

**错误响应**

无专用错误。
"""
        self.assertEqual(self.check(DESIGN + payload), [])

    def test_nested_example_error_response_is_not_a_duplicate_container(self):
        payload = HTTP.replace(
            "**使用示例**\n\n暂无可追溯的调用记录。",
            "**使用示例**\n\n##### 示例 1：权限不足\n\n**错误响应**\n\n权限不足的示例结果。",
        )
        self.assertEqual(self.check(DESIGN + payload), [])

    def test_contract_links_and_non_http_contracts(self):
        self.assertEqual(self.check(DESIGN + "\n**契约引用**：[公开操作](api.md#getresource)\n"), [])
        self.assertEqual(self.check(DESIGN + "\n[正式契约](api.md#getresource)\n"), [])
        errors = self.check(DESIGN + "\n[参考资料](guide.md#参数说明)\n")
        self.assertTrue(any("缺少固定容器" in error for error in errors), errors)
        for protocol in ("RPC", "SDK", "CLI"):
            with self.subTest(protocol=protocol):
                summary = f"\n**契约形式**：{protocol}\n**输入**：标识。\n**输出**：结果。\n**使用示例**：另链。\n**错误与恢复**：查明失败原因。\n"
                self.assertEqual(self.check(DESIGN + summary), [])

    def test_feishu_export_row_arity(self):
        markdown = (DESIGN + HTTP).replace("| id | path | string | 是 | 资源标识 | 非空 | |", "| id | path |")
        errors = self.check(markdown)
        self.assertTrue(any("数据行 2 列" in error for error in errors), errors)

    def test_manual_numbering_and_same_document_links(self):
        markdown = DESIGN + HTTP
        for number, heading in enumerate(("概述", "背景", "目标", "模块", "设计"), 1):
            markdown = markdown.replace(f"# {heading}\n", f"# {number}. {heading}\n")
        markdown = markdown.replace("## 业务与系统背景", "## 2.1 业务与系统背景")
        markdown = markdown.replace("## 现有能力与证据", "## 2.2 现有能力与证据")
        self_url = "https://test.feishu.cn/docx/sample"
        markdown = markdown.replace("(#api-设计)", f"({self_url}#heading)")
        self.assertEqual(self.check(markdown, (self_url,)), [])
        errors = self.check(markdown + "\n[外部标准](https://example.com/standard)\n", (self_url,))
        self.assertTrue(any("缺少" in error or "须有末尾" in error for error in errors), errors)

    def test_fenced_literals_and_template_residue(self):
        markdown = DESIGN + HTTP + "\n~~~~xml\n<result>【合法值】</result>\n~~~\n~~~~\n"
        self.assertEqual(self.check(markdown), [])
        errors = self.check(markdown + "\n> 模板说明：替换这一项。\n\n<待填写>\n")
        self.assertEqual(len(errors), 2, errors)

    def test_json_fences_require_strict_json_while_jsonc_allows_comments(self):
        valid = '{\n  "id": "resource"\n}'
        self.assertEqual(check_document(f"```json\n{valid}\n```", "fixture"), [])
        commented_json = '```json\n{"id":"resource"} // comment\n```'
        errors = check_document(commented_json, "fixture")
        self.assertTrue(any("json 代码块不是标准 JSON" in error for error in errors), errors)
        jsonc = '```jsonc\n{\n  "id": "resource", // explanatory comment\n}\n```'
        self.assertEqual(check_document(jsonc, "fixture"), [])

    def test_json_fences_reject_nonstandard_constants(self):
        errors = check_document('```json\n{"value": NaN}\n```', "fixture")
        self.assertTrue(any("json 代码块不是标准 JSON" in error for error in errors), errors)

    def test_json_and_jsonc_reject_compacted_nested_structures(self):
        for language in ("json", "jsonc"):
            for body in ('{"resource":{"id":"one","active":true}}', '{\n  "items": [{"id": "one"}]\n}'):
                with self.subTest(language=language, body=body):
                    errors = check_document(f"```{language}\n{body}\n```", "fixture")
                    self.assertTrue(any("逐层展开" in error for error in errors), errors)

    def test_jsonc_rejects_bad_syntax_and_unclosed_blocks(self):
        for body in ('{ "id": , }', '{ "id": 1 /* unfinished', '{ "id": NaN }'):
            with self.subTest(body=body):
                errors = check_document(f"```jsonc\n{body}\n```", "fixture")
                self.assertTrue(any("语法错误" in error for error in errors), errors)
        errors = check_document('~~~jsonc\n{\n  "id": 1\n}', "fixture")
        self.assertTrue(any("未闭合" in error for error in errors), errors)

    def test_jsonc_caption_and_native_caption_select_comment_aware_parser(self):
        body = '{\n  "id": "one", // 主体标识\n  "url": "https://example.com/a//b"\n}'
        self.assertEqual(check_document(f"配置结构（JSONC）\n```json\n{body}\n```", "fixture"), [])
        self.assertEqual(check_document(f"配置结构（JSONC）\n\n```json\n{body}\n```", "fixture"), [])
        native = '<pre lang="json" caption="配置结构（JSONC）">\n<code>' + body + '</code>\n</pre>'
        self.assertEqual(check_document(native, "fixture"), [])
        errors = check_document(f"配置结构\n```json\n{body}\n```", "fixture")
        self.assertTrue(any("不是标准 JSON" in error for error in errors), errors)

    def test_native_json_uses_decoded_content_and_preserves_line_breaks(self):
        native = '<pre lang="json" caption="响应"><code>{<br/>  &quot;id&quot;: &quot;&lt;one&gt;&quot;<br/>}</code></pre>'
        self.assertEqual(check_document(native, "fixture"), [])
        malformed = '<pre lang="jsonc" caption="结构"><code>{ "id": , }</code></pre>'
        self.assertTrue(any("语法错误" in error for error in check_document(malformed, "fixture")))

    def test_jsonc_missing_runtime_is_an_explicit_failure(self):
        with patch("check_templates.subprocess.run", side_effect=FileNotFoundError("node")) as runner:
            self.assertEqual(check_document('```json\n{\n  "id": 1\n}\n```', "fixture"), [])
            runner.assert_not_called()
            errors = check_document('```jsonc\n{\n  "id": 1\n}\n```', "fixture")
        self.assertTrue(any("JSONC 检查未完成" in error and "npm ci" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
