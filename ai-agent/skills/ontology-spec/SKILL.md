---
name: ontology-spec
description: Initialize or maintain ontology-driven project specifications (objects, relations, actions, rules), change proposals, and reusable lessons under docs/. Use when explicitly requested or when starting a new project or application. In a repository already using Ontology Spec, also use for requested behavior changes, removals, or behavior-preserving refactors that need a change proposal, for continuing an active change, and when task work produces a qualifying reusable lesson.
---

# Ontology Spec

Turn one approved ontology change into verified code and a machine-checked canonical ontology.

## When to use

- **Initialize**: When explicitly requested, or when starting a new project/application—including interactive UIs with coordinated page regions or stateful user workflows—where a machine-checkable ontology and rule set should establish scope and acceptance criteria.
- **Ongoing work**: In a repository already using Ontology Spec, activate automatically for behavior changes (including interactive UI workflows and coordinated page regions), removals, refactors, spec-preserving bugfixes, continuing an active change, or recording a qualifying reusable lesson.
- **Two change tracks**:
  - **Standard change (proposal required)**: Any change that adds, modifies, or removes `docs/ontology/` elements, introduces new observable behavior/contracts, or performs a high-impact / cross-module refactor.
  - **Lightweight fast-track (no proposal required)**: Small work that **does not change `docs/ontology/`**—specifically (a) a bugfix whose expected behavior is already defined by existing `A-*`/`R-*` entries, or (b) a localized behavior-preserving refactor. Bind tests to the affected existing `A-*`/`R-*` IDs, run RED-GREEN (for bugfix) or baseline verification (for refactor), and pass fresh `ontology-spec-check` + tests. Escalate immediately to a Standard change if any ontology edit or unapproved decision becomes necessary.
- **Detection**: Existing `docs/ontology/`, `docs/changes/`, `docs/lessons-learned/`, or `docs/constitution.md` (with `docs/ontology/` or an Ontology Spec prompt in `AGENTS.md`).
- **Do not activate** ongoing change work for answer-only, read-only, or status requests, and never create empty change or lesson records.

## Project layout

Keep all project documents under `docs/` (create files only when needed; never create a parallel `docs/specs/`):

```text
docs/
├── constitution.md              # Optional durable project-wide constraints
├── ontology/                    # Single canonical source of truth (verified only)
│   ├── objects.yaml             # O-*    (or objects/<domain>.yaml when large)
│   ├── relations.yaml           # REL-*  (or relations/<domain>.yaml when large)
│   ├── actions.yaml             # A-*    (or actions/<domain>.yaml when large)
│   └── rules.yaml               # R-*    (or rules/<domain>.yaml when large)
├── changes/
│   ├── now/<yyyy-mm-dd>-<slug>/proposal.md
│   └── ended/<yyyy-mm-dd>-<slug>/proposal.md
└── lessons-learned/
    └── <topic-slug>/[outdated-]<failed-or-success>-<yyyy-mm-dd>-<attempt-slug>.md
```

## Core invariants

1. **Verified-only ontology**: `docs/ontology/` MUST reflect verified current behavior only. Never pre-edit `docs/ontology/` for unverified work—write proposed edits under `## Ontology delta` in `proposal.md` and dry-run with `scripts/ontology-spec-check --delta <proposal.md>`.
2. **Approval gate**: Obtain explicit approval for the complete scope (with zero unresolved `[NEEDS CLARIFICATION: ...]`) before implementing. Before approval, limit edits to the active draft proposal and factual lesson notes from authorized investigation; preserve other active changes. Reuse explicit approval for the same scope; reopen approval (set back to `draft`) only for unapproved changes to behavior, ontology semantics, scope, acceptance criteria, or high-impact decisions.
3. **Explicit notice on new objects**: Whenever a change proposes or creates any new object (`O-*`), you MUST explicitly notify the user in your message—listing each new `O-*` ID, `name`, `summary`, target file, and why an existing object or `contract` rule does not suffice—before requesting approval and again when reporting the merge. Never silently introduce a new `O-*`.
4. **Governing hierarchy**: Read `docs/constitution.md` when present and honor repo instructions; follow the governing instruction hierarchy on conflict without silently rewriting it.
5. **Fresh verification gate**: Never merge into `docs/ontology/` or archive a change without fresh passing `scripts/ontology-spec-check`, `--trace`, and relevant automated tests in the current turn.
6. **Commit lifecycle**: Run [scripts/ontology-spec-commit](scripts/ontology-spec-commit) from the target Git repo root, passing `<slug>` without its date prefix (`partial-refund` -> abbr `pr`):
   - `start <slug>`: immediately when `proposal.md` is first written on disk (`spec: <slug>(<abbr>) start`).
   - `snapshot <slug> [description]`: for staged milestones—approval updates, code, tests, evidence, and ontology updates (`<abbr>: <description>`).
   - `end <slug>`: after setting `Status: completed` to move `now/` -> `ended/` and commit (`spec: <slug> finished`).

## Bundled tools

Run scripts via their paths in this skill directory:

| Script | Purpose |
| --- | --- |
| [scripts/ontology-spec-init](scripts/ontology-spec-init) `[project-dir]` | Create `docs/` directories and idempotently add the Ontology Spec prompt to root `AGENTS.md`. |
| [scripts/ontology-spec-check](scripts/ontology-spec-check) `[ontology-dir] [--delta\|--verify-merged proposal.md] [--trace path/glob]... [--strict-trace] [--ignore ID]` | Validate strict schema, reachable state machines, references, delta baselines/merged parity, and `A-*`/`R-*` test coverage. |
| [scripts/ontology-spec-check](scripts/ontology-spec-check) `impact <ID...> [--ontology-dir dir]` | List direct and transitive downstream dependents before modifying or removing IDs. |
| [scripts/ontology-spec-apply](scripts/ontology-spec-apply) `<proposal.md> [--ontology-dir dir] [--dry-run]` | Atomically apply an approved proposal's `## Ontology delta` to `docs/ontology/` while preserving comments and verifying parity. |
| [scripts/ontology-spec-export](scripts/ontology-spec-export) `[ontology-dir] [--format mermaid] [--delta proposal.md]` | Preview ER diagrams, state machines, and rule coverage tables. |
| [scripts/ontology-spec-commit](scripts/ontology-spec-commit) `{start\|snapshot\|end} <slug> [desc]` | Enforce standardized start, snapshot, and archive commits (Standard changes). |

## Workflow & references

Load only the reference needed for the current phase:

| Phase | Action | Read reference |
| --- | --- | --- |
| **1. Initialize** | Run `scripts/ontology-spec-init [project-dir]`. Add `docs/constitution.md` only when missing and durable constraints are worth retaining. | [references/constitution.md](references/constitution.md) *(only if creating constitution)* |
| **2. Draft & approve** | *(Standard change)* Check unfinished changes (`now/` + Git history), inspect affected ontology & lessons, draft `proposal.md` with `## Ontology delta` (or `None` for large refactors), run `impact` and `--delta`, explicitly notify the user of any new `O-*` object being created, commit `start`, and get full approval. | [references/change-spec.md](references/change-spec.md) and [references/ontology-schema.md](references/ontology-schema.md) |
| **3. Implement & verify** | Deliver one vertical slice at a time (RED-GREEN-REFACTOR for behavior changes; baseline-and-verify for pure refactors), tag tests with `A-*`/`R-*`, log evidence, commit `snapshot`s, and run fresh completion verification (`--delta --trace` + tests). | [references/execution-and-merge.md](references/execution-and-merge.md) |
| **4. Merge & archive** | Apply via `scripts/ontology-spec-apply <proposal.md>` (or manual edit + `--verify-merged`), run fresh canonical check + `--trace`, set `Status: completed`, run `ontology-spec-commit end <slug>`, update links, and report results. | [references/execution-and-merge.md](references/execution-and-merge.md) |
| **Fast-track** | *(Lightweight change—no ontology edit)* Cite existing `A-*`/`R-*`, run RED-GREEN bugfix or baseline refactor, verify with fresh `ontology-spec-check` + tests, and use a normal commit. Escalate to Phase 2 if ontology changes. | [references/execution-and-merge.md](references/execution-and-merge.md) |
| **Anytime: Lesson** | Record failed or successful attempts that yield reusable knowledge (skip routine activity and expected RED failures). | [references/lessons-learned.md](references/lessons-learned.md) |
