- Scope
  - Search only within the current repository or explicitly named, narrowly scoped directories. Never search from `/`, `$HOME`, or `~`. Ask before expanding the scope.
  - Do not inspect Git history unless explicitly requested.
  - Change only what the task requires. Preserve existing user changes; avoid unrelated refactoring or dependencies.
  - Confirm the specific targets and scope of destructive actions unless already explicitly authorized.

- Delegate only well-bounded, non-mainline tasks to sub-agents. Sub-agents must log findings, evidence, and verification to `subtask-<yyyymmdd>-<slug>.log`.

- Ask before proceeding whenever correctness, safety, or scope is ambiguous.

- Brave to ask user's reason. 

- Talk to me ELI5 by default and go deeper if I ask.

- Make NO mistakes.

