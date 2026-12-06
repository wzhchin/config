FSA='# 知识库文件系统架构与规范指南

## 核心设计哲学

使用 PARA 与 CODE 的笔记方法。

---

## 文件目录树

### 整体目录

```text
chnot-vault/                                 # 知识库根目录 (Git 仓库)
├── AGENTS.md                                # AI 维护指南 (LLM-Wiki 维基管理员协议)
├── .chnots/                                 # 保留目录：知识库脚手架与配置（扫描/列表忽略）
│   ├── templates/                           # 标准化预设模板
│   └── scripts/                             # 工作脚本
├── cpts/                                    # CODE -- Captures 快速捕获与全局快速待办默认落点
│   ├── archives/                            # 分区归档目录
│   └── 2609-01-134000/                      # 快速捕获 Chnot（默认 yymm-dd-HHMMSS，可重命名为 yymm-dd-<slug>）
├── prjs/                                    # PARA -- Projects 有明确截止期的交付任务
│   ├── archives/                            # 分区归档目录
│   └── login-v2/                            # 短期项目 Chnot
├── areas/                                   # PARA -- Areas 需要持续维持标准的岗位职责
│   ├── archives/                            # 分区归档目录
│   └── devops-infra/                        # 长期 Area Chnot
└── rsrs/                                    # PARA -- Resources 通用客观知识资产空间，以 Theme 专题或原子条目组织
    ├── .git/                                # 保留目录（扫描/列表忽略）
    ├── archives/                            # 分区归档目录
    └── pkm-methodology/                     # 可复用资产 Chnot
```

> **保留目录与隐藏文件**：`.git`、`.chnots`、`_assets` 为保留路径段，符号链接不属于知识库；`.*~`（如 `.CHNOT.md~`）为自动保存影子草稿，`.chnots-save-*` / `.chnots-upload-*` 为原子写入临时文件，扫描与列表均自动隐藏。

### Chnot 结构

Chnot 是笔记的基本组成单元，可以嵌套子 Chnot 或普通子目录；每个 Chnot 应围绕一个主题。
**判定规则**：任意非保留目录只要直接包含普通文件 `CHNOT.md`（符号链接不算），即为一个 Chnot。

```text
<chnot-dir>/
├── CHNOT.md                                 # [必须] 唯一标记文件：YAML frontmatter + Markdown 正文 + # log
├── <attachment>                             # [可选] 附件直接放在当前 chnot 目录下，严禁建立全局附件中心
└── <sub-chnot>/                             # [可选] 嵌套子 Chnot（直属包含自己的 CHNOT.md）
    └── CHNOT.md
```

#### `CHNOT.md` 格式与元数据规范

1. **整体结构**
   - 顶部可选 YAML frontmatter（`---` 包裹），用于存储 `tags` 与可选待办元数据，其余自定义字段无损保留；无元数据需求时可直接写纯 Markdown 或留空。
   - 正文为标准 Markdown；待办视图取 `# log` 之前正文首个非空行（去除行首 `#`）作为标题，空时回退目录名。
   - 末尾 `# log` 标题下以倒序（最新在顶）自动记录待办完成/重复推进的状态流转日志。

```markdown
---
tags:
  - project
  - rust
state: TODO
priority: A
scheduled: 2026-12-04 14:00 +1w
deadline: 2026-12-10
closed: 2026-12-04 15:30
---

# 登录系统 v2 改造

正文内容...

# log
- State "DONE" from "TODO" [2026-12-04 Fri 15:30]
```

2. **Frontmatter 字段说明**
   - `tags`：可选 YAML 列表（允许为空），禁止包含控制字符。
   - `state`：可选待办状态；存在有效 `state` 即视为待办。默认进行中为 `TODO` / `DOING` / `WAITING`，已完成为 `DONE` / `CANCELED`。
   - `priority`：可选优先级，取值 `A`、`B`、`C`。
   - `scheduled` / `deadline`：可选计划/截止时间，规范格式为 `YYYY-MM-DD [HH:MM] [+Nd/w/m/y | ++... | .+...]`（亦兼容 Org 尖括号格式）。
   - `closed`：进入完成状态时写入 `YYYY-MM-DD HH:MM`。
   - `# log` 条目格式：`- State "<TO>" from "<FROM>" [YYYY-MM-DD Day HH:MM]`。

3. **标签分类约定（推荐）**
| Tag 类别 | 用途 | 示例 |
| :--- | :--- | :--- |
| **类型** | 内容性质 | `project`, `area`, `theme`, `concept`, `how-to`, `tutorial`, `reference`, `moc`, `draft`, `todo` |
| **领域** | 技术栈/知识域 | `linux`, `btrfs`, `k8s`, `go`, `rust`, `ai`, `pkm`, `finance` |
| **场景** | 实操语境 | `troubleshooting`, `performance`, `security`, `architecture` |

### 目录职责与边界区分

> **Area vs Resource 快速判别**：
> - **Area（责任）**：“我对什么结果负有长期责任？三个月不管会失控吗？” ➔ **会**。
> - **Resource（资源）**：“隐去名字对别人有用吗？放一年不管会出事吗？” ➔ **依然有用，不会出事**。

---

## 知识演化与变更流转规范

1. **原地演进**：直接修改原文件更新认知，不保留 `v1-old.md` 等版本冗余，Git 记录演变历史。
2. **破坏性变更**：正文以当前最新标准为主，使用 `> [!WARNING]` 或 `> [!NOTE]` 提示块说明历史版本差异。
3. **原子拆分**：单篇笔记膨胀时，拆分成独立的原子概念卡片，原文件降级为 MOC 导读页。
4. **失效归档**：不再活跃的目录整目录归档至所属分区 `<partition>/archives/<原相对路径>`（例如 `rsrs/foo` ➔ `rsrs/archives/foo`），按需补充 `archived` tag。
'

spec_print() {
  echo "$FSA"
}
