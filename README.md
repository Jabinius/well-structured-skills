# Software Engineering

一套供开发团队和 AI 编程助手使用的软件工程指南。你可以用它梳理需求、编写技术方案、实现功能、评审代码和设计测试。每类任务都有对应的规范、模板或检查方法。

## 安装 Software Spec 项目助手

[software-spec](software-spec/SKILL.md) 供助手调用本机 Software Spec，支持从空目录立项、从已有 Git 提交接入项目，以及维护设计、测试反馈和评审记录。[software-engineering](software-engineering/SKILL.md) 是通用工程指南。两个 Skill 可以同时安装。

准备 Node.js、npm 和 Git，复制本仓库的 HTTPS 地址。在目标项目根目录运行以下命令，粘贴仓库地址后按回车。

```sh
read -r skill_repo && npx skills add "$skill_repo" --skill software-spec -a codex
```

Codex 在当前项目的 `.agents/skills/software-spec` 下读取技能。个人全局安装可追加 `-g`。Claude Code 用户把 `-a codex` 换成 `-a claude-code`。如果只想查看仓库提供的技能，可运行 `npx skills add "$skill_repo" --list`。

在 macOS 或 Linux 上，用 Python 3.9 或更高版本检查项目安装。下面的命令只显示帮助。

```sh
python3 -B .agents/skills/software-spec/scripts/program.py spec --help
```

执行项目操作前，按[应用安装说明](https://software-spec-official.falconest.win/#/doc/examples/install)校验并解压应用包。已有应用可以直接使用。首次安装时，在解压目录执行 `python3 -B install.py --app-only`，核对本地域名后运行 `npm start`。应用使用 Node.js 24.15 至 24.x。

重新载入技能，在目标目录告诉助手“用 software-spec 从当前 Git 提交初始化项目，把确认链接发给我”。本人在本机应用核对立项和目标版本，签发项目密钥。只在本机绑定命令的隐藏输入中填写密钥。详见[项目操作规程](software-spec/references/software-spec.md)。

## 如何使用

- **安装为 Skill**　将完整的 [software-engineering 文件夹](software-engineering/)放入工具指定的技能目录，再选用 `software-engineering`。支持链接安装的工具可直接使用该文件夹的 GitHub 链接。
- **让 AI 助手读取本地文件**　下载仓库，向助手提供 `software-engineering/SKILL.md` 的路径，告诉它“先读这份指南，按任务查阅相关规范”。
- **自行查阅**　打开[任务索引](software-engineering/SKILL.md)，按当前工作选择指南。写文档可以从[文档选用指南](software-engineering/references/软件工程/文档/文档选用指南.md)或[产品需求短稿](software-engineering/references/软件工程/文档/迭代/PRD短稿示例.md)开始。

## 任务示例

说清楚**要解决的问题、期望的结果和允许改动的范围**。以书单导入为例，下面每条都可以单独使用。

| 任务 | 可以这样提问 |
| --- | --- |
| 澄清需求 | 我想让读者批量导入书单。先问我一个最影响首版范围的问题，只讨论需求。 |
| 编写方案 | 根据现有导入接口，给开发和测试同事写一份技术方案，说明重复行、空文件和部分失败如何处理。 |
| 实现功能 | 按已确认的需求实现 CSV 书单导入，复用现有解析库，补齐测试并报告运行结果。只改本地文件。 |
| 评审代码 | 只读评审当前分支相对 `main` 的改动。重点检查导入失败后重试是否会产生重复记录，列出代码位置、影响和复现步骤。 |

涉及数据库时，先核对[设计约束](software-engineering/SKILL.md#硬边界)。这套规则禁止新增乐观锁和物理外键，变更并发控制方式需单独确认。
