# Software Engineering

在 Codex 里用 `$software-engineering` 澄清需求、写方案、实现功能或评审代码。它会根据任务选用项目规范、文档模板和检查脚本。

## 安装

复制 [software-engineering 目录](software-engineering/)的链接，替换下面的占位符后发给 Codex。

```text
$skill-installer 请安装 <粘贴目录链接>
```

也可以下载仓库，把整个 `software-engineering/` 目录放进 `$CODEX_HOME/skills/`（默认 `~/.codex/skills/`）。

## 第一次使用

在项目目录里打开 Codex，说明**要解决的问题、希望得到的结果、允许改动的范围**。以下示例可单独使用。

| 任务 | 发给 Codex 的话 |
| --- | --- |
| 明确需求 | `$software-engineering 我想让读者批量导入书单。先问最影响首版范围的一个问题，只讨论需求。` |
| 实现功能 | `$software-engineering 按已确认的需求实现 CSV 书单导入。复用现有解析库，补测重复行和空文件，运行测试并报告结果。只改本地文件。` |
| 评审代码 | `$software-engineering 只读评审当前分支相对 main 的改动。重点检查导入失败后重试会不会产生重复记录。按严重程度列出位置、复现步骤和影响。` |

写文档时可以直接指定读者和交付物，例如“给产品和测试同事写一页 PRD，列出可验证的验收条件”。参见[文档选用指南](software-engineering/references/软件工程/文档/文档选用指南.md)和[短篇 PRD 示例](software-engineering/references/软件工程/文档/迭代/PRD短稿示例.md)。

涉及数据库时先核对[设计约束](software-engineering/SKILL.md#硬边界)。这套规则禁止新增乐观锁和物理外键，变更并发控制方式需单独确认。
