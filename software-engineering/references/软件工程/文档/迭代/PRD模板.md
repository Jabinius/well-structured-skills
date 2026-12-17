> 模板说明：用于新产品、功能迭代和体验改进。成品写入[迭代目录](../../../通用规范/项目文档管理规范.md#迭代目录模板)的 `2-PRD.md`。先读[选章与试写](PRD写作指南.md)，取舍依据见[十份模板对照](PRD模板调研.md)。
> 模板说明：核心为用户与问题、目标与成效、范围与取舍、用户流程、需求与验收、风险与待确认事项。其余九节按问题选用。占位符仅展示可写的内容。无适用事实时省去该项，保留会影响决定的未知条件。已有材料能回答的内容只链接一次。短需求把一条故事、一条规则直接写进核心章节。删去说明、无关章节和空栏后连续编号。
> 模板说明：开篇用两三句写受益人、变化、价值和本次需要决定的事。已有结论注明状态与依据。负责人、时间、版本只写已知且影响读者行动的内容。整套迭代回链调研综述，独立委托仅链已有材料。
> 模板说明：用户与问题写触发时机、期望结果、现行做法、阻碍、代价和现在处理的理由。区分用户陈述、观察、推断。先讲清问题，再单列“举个例子”。用户故事用用户语言表达动机，勿编造访谈引语。
> 模板说明：问题依据与假设在有多种证据、结论有争议或判断影响范围时启用。给出原始出处和适用人群。说明维持现状的后果、哪些是推断、什么观察会推翻它。若已附用户故事表，问题段无需再复述同一故事。
> 模板说明：目标与成效比较使用前后。衡量方法交代对象、分母、入口和周期。成功标准写基线、目标与不可恶化的结果。缺基线时写获取办法。低频任务可用同一任务的前后对照，禁止编造数字。
> 模板说明：用户故事与优先级在多类用户、任务或优先级冲突时启用。每行只写一个动机与结果。能否推迟取决于推迟后谁无法完成什么，未决定的排序标为建议。
> 模板说明：范围与取舍写本轮最小完整任务、明确排除项及替代办法。产品方案比较在存在实质选择时启用，按同一用户目标比较现状与候选体验，说明哪项新事实会改变选择。
> 模板说明：本轮产品能力在一个目标包含多个可分别交付的行为时启用。先用一句话说明选定体验，再逐项回答用户能完成什么、解决哪一步困难、哪种相邻任务不包含在内。验收用同一名称回指。仅在已有跨文档引用时沿用稳定编号。
> 模板说明：产品规则与权限在多个对象、身份或状态相互影响时启用。先解释对象关系，再写谁在什么条件下能做什么，改变什么、保留什么。不涉及权限时用状态或对象界定适用者。
> 模板说明：用户流程从可辨认的起点写到确认结果，分支写回到哪里、如何继续。按任务附草图、设计稿或流程图。交互与内容在界面、文案或跨端差异影响选择时启用，按需覆盖首次、等待、无结果、部分成功及无障碍反馈。
> 模板说明：需求与验收按可单独判定的行为写。场景包含起始状态与触发动作。覆盖主路径、相邻边界、拒绝、恢复和不应变化的内容。多条故事可在场景列引用故事名。性能等质量要求写可感知条件。接口、存储和测试执行步骤另文说明。
> 模板说明：质量要求在速度、完整性、隐私、无障碍或兼容性会改变交付判断时启用。逐项说明观察对象、环境、范围、计量方法和失败条件。全称承诺逐次核对，不能用平均值代替。未确定阈值先列为待决事项。
> 模板说明：启用与效果复核在分批开放、替换旧行为、既有资料受影响或需试验时启用。写如何处理旧内容、如何观察收益和损害、何时停止扩大范围，以及受影响用户如何继续工作。
> 模板说明：风险与待确认事项先写最可能推翻方案的假设、核实方式和失败后果。决策与依赖在跨团队承诺、外部条件或尚待裁决时启用。缺少决策人或日期时写影响和可继续范围，不虚构批准。
> 模板说明：按[文档写作与审查方法](../../../通用规范/文档写作与审查方法.md)逆向核对。任取一条验收，能指出谁受益、对应哪条规则和目标。删掉示例后仍能判断范围。历史补录分开当时事实、拟验收条件与已测结果。

> 模板说明：按[目标与特性总览](../../../通用规范/文档公约.md#目标与特性总览)写开篇，交付前做[目标与正文双向核对](../../../通用规范/文档公约.md#目标与正文双向核对)。

---

# <topic> · PRD

<user_change_value>

<status_and_decision>

<scope_owner_and_links>

## 用户与问题

<user_and_trigger>

<current_path_and_cost>

<evidence_and_urgency>

<cost_of_inaction>

<user_story>

## 问题依据与假设

| 待判断的主张 | 依据与适用范围 | 尚缺的信息 | 什么结果会改变判断 |
| --- | --- | --- | --- |
| <claim> | <source_and_scope> | <uncertainty> | <counterevidence> |

## 目标与成效

<expected_change>

<why_this_target>

| 目标 | 衡量方法 | 成功标准 |
| --- | --- | --- |
| <outcome> | <sample_and_window> | <baseline_and_target> |

<protected_outcome>

## 用户故事与优先级

| 用户与处境 | 想完成的事 | 为什么重要 | 优先级与推迟代价 |
| --- | --- | --- | --- |
| <user_context> | <intent> | <benefit> | <priority_and_cost> |

## 范围与取舍

<minimum_complete_task>

<excluded_and_fallback>

<deferred_and_revisit>

<priority_tradeoff>

## 产品方案比较

<shared_criterion>

| 可选做法 | 用户能得到什么 | 代价与限制 | 采用条件 |
| --- | --- | --- | --- |
| <current_approach> | <current_benefit> | <current_cost> | <keep_if> |
| <alternative> | <new_benefit> | <new_cost> | <choose_if> |

<choice_and_reconsider>

## 本轮产品能力

<chosen_experience>

| 能力 | 对应的用户任务 | 可观察的产品行为 | 本轮边界 |
| --- | --- | --- | --- |
| <capability> | <job> | <behavior> | <limit> |

## 产品规则与权限

<objects_and_relations>

<terms_and_scope>

| 适用对象与前提 | 用户动作 | 发生的变化 | 保持不变的内容 |
| --- | --- | --- | --- |
| <actor_and_state> | <action> | <effect> | <invariant> |

<exceptions_and_priority>

<rule_source_and_status>

## 用户流程

<starting_point>

<steps_and_feedback>

<alternative_and_recovery>

<completion_signal>

## 交互与内容

<design_reference>

| 界面或状态 | 用户需要知道什么 | 可执行操作 | 操作后的反馈 |
| --- | --- | --- | --- |
| <surface_and_state> | <message> | <available_actions> | <feedback> |

## 质量要求

| 质量要求 | 适用条件与观察范围 | 衡量方式 | 不通过的条件 |
| --- | --- | --- | --- |
| <quality> | <context_and_sample> | <measure> | <failure_condition> |

## 需求与验收

<acceptance_scope>

| 场景 | 用户可见结果 | 验收标准 |
| --- | --- | --- |
| <condition_and_action> | <visible_result> | <pass_condition> |
| <boundary_and_action> | <boundary_result> | <protected_result> |

<overlap_and_exceptions>

## 启用与效果复核

<existing_user_impact>

<support_and_notice>

| 开放对象与条件 | 观察周期与信号 | 继续或暂停的依据 | 用户后续选择 |
| --- | --- | --- | --- |
| <cohort> | <review_signal> | <decision_threshold> | <fallback> |

<learning_and_next_step>

## 风险与待确认事项

<assumption_and_impact>

<verification_and_change>

<unresolved_and_default>

## 决策与依赖

| 事项 | 影响的用户或范围 | 决策依据或待满足条件 | 确认人及核对时机 | 当前处理 |
| --- | --- | --- | --- | --- |
| <decision> | <affected_scope> | <evidence_or_condition> | <owner_and_trigger> | <current_choice> |

<approved_scope_changes>
