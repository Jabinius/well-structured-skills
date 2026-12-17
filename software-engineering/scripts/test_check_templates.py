"""Regression tests for the template catalog and project-change documents."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check_templates import (
    SKILL_ROOT, check_document, check_project_sections, check_research_material, check_template,
    project_change_design_sections,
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
NORMATIVE = """# 图书事件规范
## 目的与适用范围
适用于图书事件。
## 通用规则
图书事件必须提供图书身份。
## 类型与字段规范
| 字段路径 | 描述 | 数据类型 | 必填/出现条件 | 约束 |
|-|-|-|-|-|
| book_id | 标识图书。 | string | 必填 | 非空 |
## 符合性检查
| 条款 | 核对对象 | 符合条件 |
|-|-|-|
| 图书身份 | book_id | 字段存在且非空 |
## 附录
### 用途
按图书查找相关事件，参见通用规则。
### 示例
| 字段 | 示例值 |
|-|-|
| book_id | book-001 |
"""
NAMING_STANDARD = """# 标签命名规范
## 目的与适用范围
适用于图书目录的标签编码。
## 通用规则
标签编码必须使用小写英文字母。
## 符合性检查
| 条款 | 核对对象 | 符合条件 |
|-|-|-|
| 编码规则 | 标签编码 | 每个字符均为 a 到 z |
"""
TYPE_CATALOG = """# 目录事件规范
## 目的与适用范围
适用于目录事件接收方。
## 通用规则
每条事件必须声明类型标识。
## 类型与字段规范
| 类型标识 | 描述 | 适用范围 | 约束 | 详细定义 |
|-|-|-|-|-|
| entry.created | 条目创建 | 目录事件 | 成功创建后产生 | [entry.created](#事件--entrycreated) |
| entry.removed | 条目移除 | 目录事件 | 成功移除后产生 | [entry.removed](#事件--entryremoved) |
### 事件 | entry.created
表示新条目已可读取。
| 字段路径 | 描述 | 数据类型 | 必填/出现条件 | 约束 |
|-|-|-|-|-|
| entry_id | 条目身份 | string | 必填 | 非空 |
### 事件 | entry.removed
表示已有条目被移除；接收方可清除本地索引。
## 符合性检查
| 条款 | 核对对象 | 符合条件 |
|-|-|-|
| 类型声明 | type | 值属于已定义类型 |
"""
RESEARCH_PROCESS = Path("调研过程模板.md")
RESEARCH_ENTRY = """# 账号服务 · 调研概述
本机核对两个账号时，批量查询一次请求就返回了两个结果。
## 调研问题
批量核对账号时如何降低请求次数？
## 主要结论
分开查询两个账号共需两次请求，合并查询只发出一次请求。
## 适用范围与局限
样本只有两个测试账号，未测容量与线上耗时。
## 材料索引
| 材料 | 解决的问题 |
|-|-|
| [调研过程](2-调研过程.md) | 哪个项目提供批量入口？ |
| [实验报告](3-实验报告.md) | 如何确认请求次数？ |
| [接口说明](reference/接口说明.md) | 本次比较依据是什么？ |
"""
RESEARCH_STUDY = """# 账号服务 · 调研过程
本机实验比较了核对两个账号所需的请求次数。逐条查询发出两次请求，批量查询一次就返回了相同的两条记录。
[返回调研概述](1-调研概述.md)
## 研究问题与范围
在本机读取同一对测试账号，合并查询能否用更少的请求返回相同的两条记录？
## 领域概念与相关工作
批量查询指一次请求携带多个账号标识。[接口说明](reference/接口说明.md)列出项目甲的单条入口和项目乙的批量入口，未给出客户端实际请求次数。
## 研究方法与证据
对两个入口提交相同的账号集合，按标识核对返回记录，再从[实验报告](3-实验报告.md)中的调用日志统计请求次数。
### 特性矩阵
| 特性 | 项目甲 | 项目乙 |
|-|-|-|
| 批量查询 | 逐条查询 | 支持批量 |
## 方案对比
| 方案 | 目标覆盖 | 主要变化 | 成本与限制 | 适用条件 |
|-|-|-|-|-|
| 逐条查询 | 两条记录 | 按标识分别请求 | 每条一次请求 | 仅支持单条接口 |
| 批量查询 | 两条记录 | 一次提交 | 需限制数量 | 一次可提交多个账号 |
## 结果分析与局限
两种方式都返回了相同的记录，批量请求将调用次数从两次降至一次。样本只含两个账号，未测耗时。
### 差异与取舍
| 维度 | 项目甲 | 项目乙 | 取舍依据 |
|-|-|-|-|
| 批量查询 | 单条循环 | 批量入口 | 同一对账号少发一次请求 |
## 来源清单
| 来源 | 版本 | 查阅的材料 | 访问日期 | 链接 |
|-|-|-|-|-|
| 账号服务 | 1.0.0 | 接口定义 | 2026-03-02 | [原文](reference/接口说明.md) |
"""
RESEARCH_EXPERIMENT = """# 账号服务 · 实验报告
[返回调研概述](1-调研概述.md) · [查看调研过程](2-调研过程.md)
## 实验目标
验证批量入口的调用次数。
## 环境与样本
本机测试服务中的两个账号。
## 复现步骤
对同一对账号逐条查询，再合并查询。核对返回的账号和请求次数。
## 实验结果
| 实验项 | 预期 | 实际 | 判定 | 证据 |
|-|-|-|-|-|
| 逐条查询 | 两条记录 | 两次请求，各返回一条 | 通过 | 本机调用日志 1、2 |
| 批量查询 | 一次请求 | 一次请求返回相同两条记录 | 通过 | 本机调用日志 3 |
## 结论与限制
未覆盖线上响应时间。
"""
RESEARCH_COMPARISON = """# 账号查询项目比较
比较两个已上线项目的查询入口。
## 项目全景
| 项目 | 定位 | 核心特性 | 成熟度 | 来源 |
|-|-|-|-|-|
| 项目甲 | 账号目录 | 按身份查询 | 现行 | 仓库实现 |
| 项目乙 | 成员服务 | 批量查询 | 现行 | 仓库实现 |
## 特性矩阵
| 特性 | 项目甲 | 项目乙 |
|-|-|-|
| 按身份查询 | 支持 | 支持 |
## 关注侧重点
| 项目 | 定位 | 核心机制 | 适用场景 | 不适用场景 |
|-|-|-|-|-|
| 项目甲 | 账号目录 | 身份索引 | 单账号读取 | 大批量导出 |
| 项目乙 | 成员服务 | 批量身份查询 | 批量核对 | 跨租户检索 |
## 差异与取舍
| 维度 | 项目甲 | 项目乙 | 取舍依据 |
|-|-|-|-|
| 批量查询 | 单条循环 | 批量入口 | 现有负载 |

[返回调研概述](1-调研概述.md)
"""
RESEARCH_VERIFY = """# 验证方法
记录一次批量核对发出的请求数。
## 如何取样
选取支持按身份查询的服务，排除原型。
## 验证
### 方案对比
| 方案 | 目标覆盖 | 主要变化 | 成本与限制 | 适用条件 |
|-|-|-|-|-|
| 保留单条查询 | 现有能力 | 无变更 | 请求量大 | 低负载可用 |
### 证据与复现
| 证据 | 来源位置 | 版本与环境 | 时间范围 | 覆盖限制 |
|-|-|-|-|-|
| 调用次数 | 仓库内测试报告 | 本机开发版 | 2026-03-02 | 未覆盖线上延迟 |

[返回调研概述](1-调研概述.md)
"""
REPORT = """# 账号回归测试报告
staging · 2026-11-30 10:00 · run-01
## 结论
查询账号通过。
## 用例结果
| 用例 | 预期 | 实际 | 结果 | 失败原因类型 |
|-|-|-|-|-|
| 账号查询 | 返回账号 | 返回账号 | 成功 | — |
"""


class CheckTemplatesTests(unittest.TestCase):
    def test_research_summary_reports_findings_without_directing_readers(self):
        template = Path("调研概述模板.md")
        def with_intro(first):
            body = RESEARCH_ENTRY.replace(RESEARCH_ENTRY.splitlines()[1], first)
            return check_document(body, "概述", template)

        for text in ("**建议从一个账号开始。**", "建议先看实验报告。"):
            self.assertTrue(any("以行动建议开篇" in e for e in with_intro(text)))
        for text in ("核对两个账号只发出一次请求。", "修订建议被拒绝后，原文保持不变。",
                     "建议从提交到采纳平均需要两天。",
                     "官方文档建议先查询账号。本次核对只用了一次请求。"):
            self.assertEqual([], with_intro(text))
        old = RESEARCH_ENTRY.replace("适用范围与局限", "建议与限制")
        self.assertTrue(any("适用范围与局限" in e for e in check_document(old, "概述", template)))

    def test_research_opening_requires_more_than_navigation(self):
        template = Path("调研概述模板.md")
        for lead in ("", "[查看过程](2-调研过程.md)", "```\n伪正文\n```"):
            body = RESEARCH_ENTRY.replace(RESEARCH_ENTRY.splitlines()[1], lead)
            issues = check_document(body, "概述", template)
            self.assertTrue(any("调研概述开头缺少正文" in issue for issue in issues), issues)

    def test_native_export_markup_and_placeholders(self):
        self.assertEqual(check_document('<whiteboard token="board1"></whiteboard>\n<table><tr><td>已实现</td></tr></table>', 'native'), [])
        self.assertTrue(check_document('<table><tr><td><handler></td></tr></table>', 'native'))
        self.assertTrue(check_document('<scenario>', 'native'))

    def test_api_contract_starts_with_access_without_overview_requirement(self):
        source = SKILL_ROOT / "references/软件工程/文档/API/API文档模板.md"
        content = source.read_text(encoding="utf-8")
        body = content.split("# <系统名称> API 文档 · <稳定版本标识>", 1)[1]
        self.assertTrue(body.lstrip().startswith("## 1. 接入说明"))
        self.assertNotIn("<opening_guide>", body)
        self.assertNotIn("<文档适用范围>", body)
        self.assertNotIn("目标与特性总览", content)
        self.assertEqual(check_template(source), [])

    def test_api_template_requires_four_peer_containers_and_nested_example(self):
        source = SKILL_ROOT / "references/软件工程/文档/API/API文档模板.md"
        content = source.read_text(encoding="utf-8")
        for changed in (
            content.replace("##### 错误响应", "**错误响应**", 1),
            content.replace("###### 示例 1：", "##### 示例 1：", 1),
        ):
            with self.subTest(changed=changed[-120:]), tempfile.TemporaryDirectory() as temporary:
                candidate = Path(temporary) / source.name
                candidate.write_text(changed, encoding="utf-8")
                self.assertTrue(check_template(candidate))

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

    def test_query_plan_has_one_owner_across_the_whole_design(self):
        no_queries = "\n## 5.3 表设计\n无适用查询：已核对全部入口。\n"
        misplaced = QUERY_ONLY.replace("## 表设计", "## 监控设计")
        for broken in (QUERY_ONLY * 2, QUERY_ONLY + no_queries, no_queries + QUERY_ONLY,
                       QUERY_ONLY + misplaced, misplaced, no_queries + misplaced):
            with self.subTest(document=broken):
                errors = "\n".join(self.check(DESIGN + HTTP + broken))
                self.assertIn("查询计划", errors)
                if no_queries in broken:
                    self.assertIn("无适用查询说明与查询计划冲突", errors)
        self.assertEqual(self.check(DESIGN + HTTP + no_queries + "\n```md\n" + QUERY_ONLY + "\n```\n"), [])

    def test_change_details_require_complete_template_tables_when_retained(self):
        self.assertEqual([], self.check(DESIGN + HTTP))
        sections = project_change_design_sections()
        for name, values in (
            ("缓存设计", ["账号查询", "减少回源", "账号摘要，重复读取", "账号表，允许陈旧一分钟",
                      "租户和账号 ID", "摘要对象，不缓存空值", "本地命中或回源", "60 秒，按活跃数估算",
                      "过期回源，失败透传", "提交后按账号失效", "跨节点最多一分钟", "过期回源测试"]),
            ("日志设计", ["账号查询摘要", "定位慢请求", "完成时 INFO", "lookup，查询结束", "入口请求号与耗时",
                      "省略账号原文", "入口注入并清理", "由入口记录", "应用日志按请求号查询", "采集回读"]),
        ):
            header, separator = [line for line in sections[name].splitlines() if line.startswith("|")][:2]
            lead = DESIGN + HTTP + "\n## " + name + "\n"
            row = "| " + " | ".join(values) + " |"
            complete = "\n".join((header, separator, row))
            self.assertEqual([], self.check(lead + complete))
            columns = header.split("|")
            columns[1], columns[2] = columns[2], columns[1]
            for bad in ("仅写说明", "| 设计项 | 方案 |\n|-|-|\n| 名称 | 查询 |",
                        complete.replace("验证证据", "备注"), complete.replace(header, "|".join(columns)),
                        complete.replace(row, ""), complete.replace(values[-1], "")):
                with self.subTest(section=name, table=bad):
                    self.assertTrue(any(name in error for error in self.check(lead + bad)))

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

    def test_document_cli_verifies_numbering_and_visual_ratio(self):
        command = [sys.executable, str(SKILL_ROOT / "scripts/check_templates.py"), "--document", "-"]
        body = "# 1 账号查询\n\n查询时只返回当前账号的数据。\n\n## 1.1 结果\n\n- 返回本人记录。\n"
        valid = subprocess.run(command, input=body, text=True, capture_output=True)
        self.assertEqual(0, valid.returncode, valid.stderr)
        for old, new, error in (("1.1 结果", "结果", "1.1"), ("1.1 结果", "1.3 结果", "1.1"),
                                ("1.1 结果", "1.1 1.1 结果", "1.1"), ("- 返回", "返回", "20%")):
            with self.subTest(replacement=new):
                result = subprocess.run(command, input=body.replace(old, new), text=True, capture_output=True)
                self.assertNotEqual(0, result.returncode)
                self.assertIn(error, result.stderr)

    def test_document_cli_reads_visible_html_report_sections_and_columns(self):
        body = """
<h1 id="top">1 按名称查询目录 · 测试报告</h1>
<p><a href="1-调研综述.md">按名称查询</a>已按<a href="4-测试方案.md">测试方案</a>核对。</p>
<h2 id="验证范围">1.1 验证范围</h2><p>测试环境中的两个账号。</p>
<h2 id="观察结果">1.2 观察结果</h2>
<table><thead><tr><th>场景</th><th>预期</th><th>实际观察</th><th>判定</th><th>证据</th></tr></thead>
<tbody><tr><td data-label="场景"><div>同名查询</div></td>
<td data-label="预期"><div>返回本人条目</div></td>
<td data-label="实际观察"><div>只返回本人条目</div></td>
<td data-label="判定"><div>通过</div></td>
<td data-label="证据"><div><a href="reference/记录.md">查询记录</a></div></td></tr></tbody></table>
<h2 id="证据与局限">1.3 证据与局限</h2><p>未验证共享条目。</p>"""
        shell = (SKILL_ROOT / "assets/迭代测试报告模板.html").read_text(encoding="utf-8")
        html = (shell.replace("@@title", "按名称查询目录 · 测试报告").replace("@@kind", "feature")
                .replace("@@record", "2024-02-29").replace("@@body", body))
        for name in ("top", "验证范围", "观察结果", "证据与局限"):
            self.assertIn(f'href="#{name}"', html)
        template = SKILL_ROOT / "references/软件工程/文档/迭代/迭代测试报告模板.md"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "5-测试报告.html"
            command = [sys.executable, str(SKILL_ROOT / "scripts/check_templates.py"),
                       "--document", str(path), "--template", str(template)]
            path.write_text(html, encoding="utf-8")
            valid = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(0, valid.returncode, valid.stderr)
            stdin = [*command[:3], "-", *command[4:]]
            evidence = '<a href="reference/记录.md">查询记录</a>'
            nested = html.replace(evidence, f"<p>{evidence}</p>")
            valid = subprocess.run(stdin, input=nested, text=True, capture_output=True)
            self.assertEqual(0, valid.returncode, valid.stderr)
            failed = ('<tr><td data-label="场景"><div>空值</div></td>'
                      '<td data-label="预期"><div>不报错</div></td>'
                      '<td data-label="实际观察"><div>报错</div></td>'
                      '<td data-label="判定"><div><p>失败</p></div></td></tr>')
            for old, new, issue in (
                ("</tbody>", failed + "</tbody>", "表头 5 列，数据行 4 列"),
                (evidence, '<p><a href="reference/记录.md"></a><code> </code></p>', "每列均须有内容"),
                (evidence, '<span hidden>样本</span><template>样本</template><script>let n=1;</script>',
                 "每列均须有内容"),
                ("1.2 观察结果", "观察结果", "1.2"),
                ("实际观察", "备注", "表头"),
                ('id="top"', "", "top"),
                ('id="观察结果"', 'id="结果"', "观察结果"),
                ('data-label="证据"', "", "data-label"),
                ('data-label="判定"', 'data-label="场景"', "data-label"),
                ("<div>同名查询</div>", "同名查询", "div"),
            ):
                with self.subTest(invalid=old):
                    path.write_text(html.replace(old, new), encoding="utf-8")
                    result = subprocess.run(command, text=True, capture_output=True)
                    self.assertNotEqual(0, result.returncode)
                    self.assertIn(issue, result.stderr)

    def test_main_templates_require_api_and_table_diff_skeletons(self):
        for name in ("项目设计模板.md", "项目变更方案模板.md"):
            group = "设计" if name == "项目设计模板.md" else "方案"
            source = SKILL_ROOT / "references" / "软件工程" / "文档" / group / name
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
        source = SKILL_ROOT / "references" / "软件工程" / "文档" / "设计" / "项目设计模板.md"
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
        source = SKILL_ROOT / "references" / "软件工程" / "文档" / "方案" / "项目变更方案模板.md"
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
        source = SKILL_ROOT / "references" / "软件工程" / "文档" / "API" / "API文档模板.md"
        lines = source.read_text(encoding="utf-8").splitlines()
        first_heading = next(index for index, line in enumerate(lines) if line.startswith("# "))
        lines.insert(first_heading + 1, "> 模板说明：这段说明误入成品骨架。")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text("\n".join(lines) + "\n", encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("模板说明须集中在首个一级标题之前" in error for error in errors), errors)

    def test_api_scenario_template_uses_a_fillable_product_title(self):
        source = SKILL_ROOT / "references" / "软件工程" / "文档" / "API" / "API场景操作指南模板.md"
        content = source.read_text(encoding="utf-8")
        self.assertEqual(check_template(source), [])
        broken = content.replace("# <业务场景名称>操作指南", "# API 场景操作指南模板", 1)
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("成品标题须为" in error for error in errors), errors)

    def test_normative_document_accepts_field_and_naming_standards(self):
        template = Path("规范类文档模板.md")
        self.assertEqual(check_document(NORMATIVE, "field standard", template), [])
        self.assertEqual(check_document(NAMING_STANDARD, "naming standard", template), [])
        self.assertEqual(check_document(TYPE_CATALOG, "type catalog", template), [])

    def test_numbered_design_standard_routes_to_normative_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "B-重要设计"
            folder.mkdir()
            path = folder / "B5-规范-图书事件.md"
            path.write_text(NORMATIVE, encoding="utf-8")
            errors = check_project_sections(root, {path.relative_to(root).as_posix()})
            self.assertEqual(["B-重要设计: 缺少 B1-项目设计.md"], errors)
            path.rename(folder / "B5-规范.md")
            errors = check_project_sections(root, {"B-重要设计/B5-规范.md"})
            self.assertTrue(any("规范主题" in error for error in errors))

    def test_normative_document_requires_content_and_exact_type_index(self):
        template = Path("规范类文档模板.md")
        variants = (
            (NAMING_STANDARD.replace("标签编码必须使用小写英文字母。", ""), "通用规则"),
            (NAMING_STANDARD.replace("| 编码规则 | 标签编码 | 每个字符均为 a 到 z |", ""), "判定条款"),
            (TYPE_CATALOG.replace("entry.removed | 条目移除", "entry.deleted | 条目移除"), "缺少同名定义"),
            (TYPE_CATALOG.replace("### 事件 | entry.removed", "### 事件 | entry.deleted"), "缺少同名索引"),
            (TYPE_CATALOG.replace("表示新条目已可读取。", "").replace("| entry_id | 条目身份 | string | 必填 | 非空 |", ""), "字段表没有实际字段"),
            (TYPE_CATALOG.replace("[entry.created](#事件--entrycreated)", "待补"), "详细定义链接"),
            (NAMING_STANDARD.replace("## 符合性检查", "### 执行过程\n\n先注册再检查。\n## 符合性检查"), "模板外子章节"),
            (NORMATIVE.replace("## 符合性检查", "### 类型 | book\n\n多余。\n## 符合性检查"), "仅字段规范不设置类型子章节"),
        )
        for broken, expected in variants:
            with self.subTest(expected=expected):
                errors = check_document(broken, "fixture", template)
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_normative_document_rejects_body_example_column_and_migration_section(self):
        template = Path("规范类文档模板.md")
        bad = NORMATIVE.replace("必填/出现条件 | 约束 |", "必填/出现条件 | 示例值 |", 1)
        bad = bad.replace("## 附录", "## 扩展与兼容\n\n保留旧接口。\n\n## 附录", 1)
        errors = check_document(bad, "fixture", template)
        self.assertTrue(any("示例值应移至附录" in error for error in errors), errors)
        self.assertTrue(any("模板外二级章节：扩展与兼容" in error for error in errors), errors)

    def test_normative_template_rejects_field_header_drift(self):
        source = SKILL_ROOT / "references" / "软件工程" / "文档" / "规范类" / "规范类文档模板.md"
        content = source.read_text(encoding="utf-8")
        broken = content.replace("| 字段路径 | 描述 |", "| 字段 | 描述 |", 1)
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("规范类文档模板缺少固定表头" in error for error in errors), errors)

    def test_research_folder_checks_fixed_sections_and_project_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "C-调研/2026-03-02-账号服务"
            (directory / "reference").mkdir(parents=True)
            entry = directory / "1-调研概述.md"
            entry.write_text(RESEARCH_ENTRY, encoding="utf-8")
            links = {entry.relative_to(root).as_posix()}
            (directory / "3-实验报告.md").write_text(RESEARCH_EXPERIMENT, encoding="utf-8")
            (directory / "reference/接口说明.md").write_text("# 接口说明\n项目甲按单个账号标识查询，项目乙一次可传多个标识。", encoding="utf-8")
            study = directory / "2-调研过程.md"
            study.write_text(RESEARCH_STUDY, encoding="utf-8")
            self.assertEqual([], check_project_sections(root, links))
            for old, new, expected in (
                ("| 特性 | 项目甲 | 项目乙 |", "| 特性 | 项目甲 | 项目甲 |", "特性矩阵"),
                ("| 维度 | 项目甲 | 项目乙 |", "| 维度 | 项目甲 | 项目丙 |", "差异与取舍"),
                ("目标覆盖", "目标", "方案对比"),
                ("访问日期", "采样日期", "来源清单"),
                ("## 研究问题与范围", "## 调研范围与方法", "研究问题与范围"),
                ("## 领域概念与相关工作", "## 现状与证据", "领域概念与相关工作"),
                ("## 研究方法与证据", "## 关于本文", "研究方法与证据"),
                ("## 结果分析与局限", "## 取舍依据", "结果分析与局限"),
            ):
                with self.subTest(column=old):
                    study.write_text(RESEARCH_STUDY.replace(old, new), encoding="utf-8")
                    errors = check_project_sections(root, links)
                    self.assertTrue(any(study.name in e and expected in e for e in errors), errors)

    def test_research_fragments_do_not_substitute_for_the_complete_process(self):
        self.assertEqual([], check_document(RESEARCH_STUDY, "research", RESEARCH_PROCESS))
        self.assertTrue(check_document(RESEARCH_COMPARISON, "research", RESEARCH_PROCESS))

    def test_research_context_requires_text_beyond_links_headings_and_code(self):
        for name in ("研究问题与范围", "领域概念与相关工作"):
            prefix, body = RESEARCH_STUDY.split(f"## {name}\n")
            original, suffix = body.split("\n## ", 1)

            def check(replacement):
                document = f"{prefix}## {name}\n{replacement}\n## {suffix}"
                return check_document(document, "research", RESEARCH_PROCESS)

            self.assertEqual([], check(f"### 说明\n{original}"))
            self.assertEqual([], check(f"| 内容 |\n| --- |\n| {original} |"))
            for empty in ("", "  \n", "### 说明", "`get(id)`", "~~~py\nget(id)\n~~~",
                          "```md\n### 示例\n正文\n```", "<pre>get(id)</pre>", "<code>get(id)</code>",
                          "[接口说明](reference/接口说明.md)", "1. [实验报告](3-实验报告.md)",
                          "### 说明\n[[接口说明]]", "<!-- 说明 -->", "| 内容 |\n| --- |"):
                with self.subTest(chapter=name, empty=empty):
                    errors = check(empty)
                    self.assertTrue(any(name in e and "没有正文" in e for e in errors), errors)

    def test_research_comparison_is_optional_but_ordered_and_tabular_when_present(self):
        before, rest = RESEARCH_STUDY.split("## 方案对比\n")
        table, after = rest.split("## 结果分析与局限\n")
        comparison = "## 方案对比\n" + table
        result = "## 结果分析与局限\n" + after

        def check(document):
            return check_document(document, "research", RESEARCH_PROCESS)

        self.assertEqual([], check(before + result))
        self.assertTrue(any("固定表头" in e for e in check(before + "## 方案对比\n仅有结论。\n" + result)))
        for invalid in (before + comparison * 2 + result, before + result + comparison,
                        before.replace("## 研究方法与证据", comparison + "## 研究方法与证据") + result,
                        RESEARCH_STUDY.replace("研究问题与范围", "临时").replace(
                            "领域概念与相关工作", "研究问题与范围").replace("临时", "领域概念与相关工作")):
            with self.subTest(document=invalid):
                self.assertTrue(any("章序应为" in e for e in check(invalid)))

    def test_research_material_accepts_independent_sections(self):
        for material in (
            RESEARCH_VERIFY, RESEARCH_COMPARISON, RESEARCH_VERIFY + "\n## 误差范围\n小样本仅供参考。",
            "# 本机测量\n\n共发起五次只读请求。",
            "# 访谈提纲\n## 访谈方法\n逐一询问参与者。\n## 差异与取舍\n仅保留高频选项。",
        ):
            with self.subTest(material=material):
                self.assertEqual([], check_research_material("research", material))
        self.assertEqual([], check_document(REPORT, "report", Path("测试报告模板.md")))

    def test_research_material_requires_title_and_body(self):
        for material in ("", "只有正文", "## 只有小节\n正文。", "# 标题\n\n", "# 标题\n## 空章节",
                         "# 标题\n## 空章节\n## 结果\n有内容。", "# 标题\n[返回](1-调研概述.md)"):
            with self.subTest(material=material):
                self.assertTrue(check_research_material("research", material))

    def test_research_template_preserves_comparison_columns(self):
        source = SKILL_ROOT / "references/软件工程/文档/调研" / RESEARCH_PROCESS
        self.assertEqual([], check_template(source))
        content = source.read_text(encoding="utf-8")
        for column, replacement, expected in (
            ("## 研究方法与证据", "## 补充说明\n\n<note>\n\n## 研究方法与证据", "章序"),
            ("目标覆盖", "目标", "方案对比"),
            ("| 特性 | <project_a>", "| 特性 | 项目甲", "特性矩阵"),
            ("| 维度 | <project_a>", "| 维度 | 项目甲", "差异与取舍"),
            ("访问日期", "发布日期", "来源清单"),
        ):
            with self.subTest(column=column), tempfile.TemporaryDirectory() as temporary:
                candidate = Path(temporary) / source.name
                candidate.write_text(content.replace(column, replacement), encoding="utf-8")
                errors = check_template(candidate)
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_research_material_checks_only_retained_tables(self):
        for material, old, new, expected in (
            (RESEARCH_VERIFY, "目标覆盖", "目标", "方案对比"),
            (RESEARCH_VERIFY, "来源位置", "附件", "证据与复现"),
            (RESEARCH_VERIFY, "未覆盖线上延迟", " ", "证据与复现"),
            (RESEARCH_VERIFY.replace("证据与复现", "原始样本"), "未覆盖线上延迟", " ", "原始样本"),
            (RESEARCH_COMPARISON, "| 特性 | 项目甲 | 项目乙 |", "| 特性 | 项目甲 | 项目甲 |", "特性矩阵"),
            (RESEARCH_COMPARISON, "| 维度 | 项目甲 | 项目乙 |", "| 维度 | 项目甲 | [项目甲](a.md) |", "差异与取舍"),
            (RESEARCH_COMPARISON, "| 按身份查询 | 支持 | 支持 |", "", "特性矩阵"),
            (RESEARCH_COMPARISON, "| 按身份查询 | 支持 | 支持 |", "| 按身份查询 | 支持 |  |", "特性矩阵"),
            (RESEARCH_COMPARISON, "| 特性 | 项目甲 | 项目乙 |", "| 特性 | 项目丙 | 项目丁 |", "特性矩阵"),
            (RESEARCH_COMPARISON, "| 维度 | 项目甲 | 项目乙 |", "| 维度 | 项目甲 | 项目丙 |", "差异与取舍"),
            (RESEARCH_COMPARISON, "| 项目乙 | 成员服务 | 批量身份查询 | 批量核对 | 跨租户检索 |", "", "关注侧重点"),
        ):
            with self.subTest(old=old, new=new):
                errors = check_research_material("research", material.replace(old, new))
                self.assertTrue(any(expected in error for error in errors), errors)
        linked = RESEARCH_COMPARISON.replace("| 项目甲 | 账号目录 |", "| [项目甲](local.md) | 账号目录 |", 1)
        self.assertEqual([], check_research_material("research", linked))
        single = "# 本地查询比较\n## 特性矩阵\n| 特性 | 项目甲 |\n|-|-|\n| 最新状态 | 可用 |"
        self.assertTrue(check_research_material("research", single))

    def test_research_numbered_citations_match_sources(self):
        cited = "# 账号服务说明\n\n详见[1](https://example.org/spec#api)。\n"
        sources = """## 附录
### 来源清单
| 编号 | 来源 | 版本 | 访问日期 | 链接 |
|-|-|-|-|-|
| [1] | 接口定义 | 1.0.0 | 2026-03-02 | [原文](https://example.org/spec) |
"""
        self.assertEqual([], check_research_material("research", cited + sources))
        local = cited.replace("https://example.org/spec#api", "#来源清单")
        self.assertEqual([], check_research_material("research", local + sources))
        for suffix in ("", sources.split("| [1]")[0], sources.replace("[1]", "[2]"),
                       sources.replace("/spec", "/other"), sources.replace("2026-03-02", ""),
                       sources + "| [1] | 接口说明 | 1.0.0 | 2026-03-02 | https://example.org/spec |\n"):
            with self.subTest(suffix=suffix):
                errors = check_research_material("research", cited + suffix)
                self.assertTrue(any("来源清单" in error for error in errors), errors)

    def test_research_source_list_without_numbered_citations(self):
        text = """# 账号服务资料
详见[接口说明](https://example.org/spec)。示例 `[1](https://example.org/spec)`。
## 来源清单
| 来源 | 版本 | 查阅的材料 | 访问日期 | 链接 |
|-|-|-|-|-|
| 账号服务 | 1.0.0 | 接口定义 | 2026-03-02 | [原文](https://example.org/spec) |
"""
        self.assertEqual([], check_research_material("research", text))
        self.assertEqual([], check_research_material("research", text.split("## 来源清单")[0]))
        local = text.replace("https://example.org/spec", "2-接口定义.md")
        self.assertEqual([], check_research_material("research", local))
        for broken in (text.replace("2026-03-02", ""), text.replace("[原文](https://example.org/spec)", "缺失"),
                       text.replace("访问日期", "说明")):
            with self.subTest(broken=broken):
                self.assertTrue(check_research_material("research", broken))

    def test_report_rejects_sections_between_conclusion_and_cases(self):
        broken = REPORT.replace("## 用例结果", "## 范围\n账号查询\n## 用例结果")
        errors = check_document(broken, "report", Path("测试报告模板.md"))
        self.assertTrue(any("须按结论、用例结果" in error for error in errors), errors)

    def test_report_template_rejects_wrong_case_header(self):
        source = SKILL_ROOT / "references" / "软件工程" / "测试" / "测试报告模板.md"
        broken = source.read_text(encoding="utf-8").replace("| 用例 | 预期 | 实际 | 结果 | 失败原因类型 |", "| 用例 | 实际 | 判定 |")
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / source.name
            candidate.write_text(broken, encoding="utf-8")
            errors = check_template(candidate)
        self.assertTrue(any("用例结果”缺少固定表头" in error for error in errors), errors)

    def test_report_optional_coverage_section_uses_its_fixed_table(self):
        coverage = "\n### 范围外未覆盖\n\n| 用例 | 未覆盖原因与依据 |\n| --- | --- |\n| C2 | 本轮范围不含归档；依据：[测试方案](plan.md) |\n"
        self.assertEqual(check_document(REPORT + coverage, "report", Path("测试报告模板.md")), [])
        for broken, expected in (
            (REPORT + coverage.replace("未覆盖原因与依据", "备注"), "范围外未覆盖”缺少固定表头"),
            (REPORT + coverage.replace("| C2 | 本轮范围不含归档；依据：[测试方案](plan.md) |", ""), "范围外未覆盖”缺少实际用例"),
            (REPORT + coverage + "\n### 临时统计\n\n另算一遍。", "模板外子章节"),
        ):
            with self.subTest(expected=expected):
                errors = check_document(broken, "report", Path("测试报告模板.md"))
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_report_template_requires_the_optional_coverage_skeleton(self):
        source = SKILL_ROOT / "references/软件工程/测试/测试报告模板.md"
        content = source.read_text(encoding="utf-8")
        for broken, expected in (
            (content.replace("未覆盖原因与依据", "备注", 1), "范围外未覆盖”缺少固定表头"),
            (content.split("### 范围外未覆盖", 1)[0], "条件子节“范围外未覆盖”"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temporary:
                candidate = Path(temporary) / source.name
                candidate.write_text(broken, encoding="utf-8")
                errors = check_template(candidate)
                self.assertTrue(any(expected in error for error in errors), errors)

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
