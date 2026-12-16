---
name: meeting-minutes
description: >-
  Generate structured Markdown meeting minutes from speech-to-text transcripts,
  speaker-labeled logs, or rough notes. Skims the input first to select the
  best-fitting template (defaulting to timeline), then saves to
  meetings/YYYY-MM-DD-<topic>.md. Use when the user asks to create meeting
  minutes, summarize a meeting transcript, 整理会议纪要, 生成会议纪要,
  or 整理逐字稿.
---

# Meeting Minutes

Transform raw speech-to-text transcripts (语音转文字/逐字稿), speaker logs, or rough notes into structured Markdown meeting minutes and save them to disk.

## Workflow

### 1. Gather & Skim Input (先粗读一遍)

- Accept pasted text, transcript files (`.txt`, `.md`, `.srt`, `.vtt`), or rough notes. Read referenced files first.
- **Skim the entire input first** to grasp:
  - Whether timestamps exist and whether discussion flows chronologically or jumps across topics.
  - Meeting type (general sync, rapid standup, technical/design review, incident postmortem, or long exploratory session).
  - Density of decisions, debates, and action items.
- Never fabricate missing dates, participant names, timestamps, owners, or deadlines. Mark unknown owners/deadlines as `待定`, and unknown metadata as `待补充`.

### 2. Select Template

If the user specifies a template, use it. Otherwise, pick the best-fitting template from the table below after skimming (**default to `timeline`** when no other template is clearly a better fit). Read [templates.md](./references/templates.md) for the exact Markdown structure of each template.

| Template | Best For | Key Signals in Input |
| --- | --- | --- |
| **`timeline` (默认)** | 带时间戳的逐字稿、长会回溯、按阶段推进的讨论 | 有 `[time]` 时间戳、按时间顺序展开、需要保留过程脉络 |
| **`standard` (标准平衡版)** | 周会、项目对齐会、多议题跨团队同步 | 议题分散或反复穿插、有明确拍板结论与多项待办任务 |
| **`quick-sync` (极简行动版)** | 站会、短会、纯同步进度与分工 | 篇幅短、几乎无方案争论，重点只有结果和谁做什么 |
| **`review` (方案评审 / 复盘版)** | 技术评审、需求评审、故障复盘（Postmortem） | 围绕单一方案/事故展开，含方案对比、优劣权衡、根因与改进项 |

### 3. Clean & Distill Content

1. **Denoise**: Strip filler words, verbal stumbles, repetition, and small talk.
2. **Handle ASR errors carefully**: Fix obvious homophone typos only when unambiguous from context. Keep uncertain names, metrics, or terms as-is and flag them for confirmation instead of guessing.
3. **Separate signal types**: Clearly distinguish **confirmed decisions**, **open discussions/trade-offs**, **action items** (task + owner + deadline), and **open questions/risks**.
4. **Match input language**: Default to Simplified Chinese for Chinese or bilingual CN/EN technical meetings, keeping standard English terms intact.

### 4. Save to Markdown File

- **Default path**: `./meetings/YYYY-MM-DD-<主题>.md` under the current working directory (create `meetings/` if needed), unless the user specifies another path or asks only for chat output.
- **Filename sanitization**: Keep `<主题>` short and descriptive; replace spaces and path-unsafe characters (`/ \ : * ? " < > |`) with `-`. If the date is unknown, omit the date prefix or ask the user.
- **Overwrite guard**: Check if the target file already exists before writing. Never silently overwrite—ask or confirm a suffix (e.g., `-2`) first.

### 5. Reply to User

Respond concisely with:

- The saved file path (clickable link) and **which template was selected and why** (based on the initial skim).
- A brief summary of key conclusions and Action Items.
- Any `待定` / `待确认` items needing user follow-up.
