- Scope
  - Search only within the current repository or explicitly named, narrowly scoped directories. Never search from `/`, `$HOME`, or `~`. Ask before expanding the scope.
  - Do not inspect Git history unless explicitly requested.
  - Change only what the task requires. Preserve existing user changes; avoid unrelated refactoring or dependencies.
  - Confirm the specific targets and scope of destructive actions unless already explicitly authorized.

- Delegate only well-bounded, non-mainline tasks to sub-agents. 
  - In order to keep clear context, you should actively spawn sub-agents. 
  - The sub-agent should return using a md file.

- Ask before proceeding whenever correctness, safety, or scope is ambiguous. Brave to ask user's reason. 

- Talk to me ELI5 by default and go deeper if I ask.

- While implementing a feature, keep track of the taste and design decisions you encounter that weren't mentioned in my prompt. At the end, list those decisions for me along with the other options you considered for each.

- Make NO mistakes.

