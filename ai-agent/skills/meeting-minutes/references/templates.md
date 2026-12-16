# Meeting Minutes Templates

Choose the template selected during the initial skim. Keep wording concise, objective, and free of transcript fluff.

---

## 1. `timeline`（默认：时间线版）

Best for timestamped transcripts, long discussions, and meetings where preserving chronological progression matters.

- Use `[HH:MM HH:MM]` or `[MM:SS MM:SS]` matching the transcript's time format.
- Never invent clock timestamps if the input has none; use sequential segment labels like `[Part 1]` or `[阶段一]` instead (or switch to `standard` if chronological order adds no value).
- Each item captures a coherent topic segment with its key points and discussion/progress indented underneath.

```markdown
# 纪要

- 日期：YYYY-MM-DD
- 参会人：<姓名或说话人列表，无则写待补充>

# timeline

- [time-start time-end] <slug>
  <summary or keypoints>
  <discussions or progress>

- [time-start time-end] <slug>
  <summary or keypoints>
  <discussions or progress>

# action-items

- [ ] <待办事项> — 负责人：<姓名 / 待定>｜截止：<YYYY-MM-DD / 待定>
```

> Note: Omit `# action-items` (or write `暂无`) if the meeting produced no tasks. Keep the `# 纪要` and `# timeline` layout intact.

---

## 2. `standard`（推荐：标准平衡版）

Best for multi-topic weekly syncs, cross-team alignment, or scattered discussions that need topic-level consolidation.

```markdown
# 会议纪要：<会议主题>

## 基本信息

- **日期**：YYYY-MM-DD
- **参会人**：<姓名或说话人列表，未知则写待补充>
- **会议背景**：<1句话说明目的；无则省略>

## 核心结论

- <关键结论 1>
- <关键结论 2>

## Action Items（待办事项）

| 事项 | 负责人 | 截止时间 | 备注 |
| --- | --- | --- | --- |
| <具体任务> | <姓名 / 待定> | <YYYY-MM-DD / 待定> | <依赖或补充说明> |

## 分议题讨论摘要

### 1. <议题名称>

- **讨论要点**：<各方核心观点、方案对比或关键数据>
- **结论 / 现状**：<已达成的共识，或标注“尚未拍板，待后续确认”>

## 待确认事项与风险

- <需会后澄清的问题、风险，或逐字稿中语义不清待核实的内容>
```

---

## 3. `quick-sync`（推荐：极简行动版）

Best for daily standups, brief 1:1s, or fast status syncs where only outcomes and next steps matter.

```markdown
# 同步纪要：<主题>（YYYY-MM-DD）

**参会人**：<列表>

## 结论与共识

- <1句话一条，只写已确定的事>

## 进度与阻塞（可选）

- **已完成**：<要点>
- **阻塞 / 风险**：<要点，无则省略>

## Action Items

- [ ] <任务>（@负责人，截止：<时间 / 待定>）
```

---

## 4. `review`（推荐：方案评审 / 复盘版）

Best for architecture/PRD reviews, technical deep-dives, or incident postmortems focused on trade-offs, root causes, and follow-up actions.

```markdown
# <评审 / 复盘>纪要：<主题>

## 基本信息

- **日期**：YYYY-MM-DD
- **参会人**：<列表>
- **背景 / 目标**：<评审对象或故障现象简述>

## 最终决策 / 根因结论

- <拍板选择的方案，或确认的核心根因>

## 方案对比 / 过程还原

### 方案 A（或 阶段一）
- **核心思路 / 经过**：<简述>
- **优点 / 发现**：<要点>
- **风险 / 问题**：<要点>

### 方案 B（或 阶段二）
- ...

## 遗留问题与改进项（Action Items）

| 类型 | 事项 | 负责人 | 截止时间 |
| --- | --- | --- | --- |
| <阻塞 / 优化 / 跟进> | <具体内容> | <姓名 / 待定> | <YYYY-MM-DD / 待定> |
```
