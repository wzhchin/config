# Change Proposal Reference

Use this guide for **Standard changes** when drafting, updating, or reviewing `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md`. Also read [ontology-schema.md](ontology-schema.md) whenever adding or modifying ontology elements.

> **Skip proposal creation (Lightweight fast-track)** when the work does **not** add, modify, or remove any `docs/ontology/` element—specifically a spec-preserving bugfix against existing `A-*`/`R-*` rules or a localized behavior-preserving refactor. Follow Section 2b in [execution-and-merge.md](execution-and-merge.md) instead, and escalate here immediately if any ontology change or high-impact decision emerges.

## 1. Pre-draft checks

1. **Inspect context**: Read repo instructions, `docs/constitution.md` (if present), every affected file under `docs/ontology/`, and relevant `docs/lessons-learned/<topic-slug>/` notes to avoid repeating failed approaches under the same conditions.
2. **Check unfinished changes**: Inspect both `docs/changes/now/` and the current branch's Git history.
   - Read available proposals under `now/`.
   - In Git history, match each `spec: <slug>(<abbr>) start` commit with a later `spec: <slug> finished` commit for the same change directory (use changed paths to distinguish reused slugs).
   - Treat any directory under `now/` or any unmatched `start` commit as unfinished. If directory state and Git history disagree, report the discrepancy instead of assuming completion.
3. **Handle active changes**:
   - Continuing an unfinished change with an available proposal: resume that proposal (if its proposal is missing, resolve the discrepancy first).
   - Starting a different change while unfinished changes exist: inform the user which changes are unfinished before creating files, suggest a separate Git worktree for the new change, and preserve existing changes' files and commits.

## 2. Drafting rules

- **Directory naming**: `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md`, using the proposal's creation date and a short kebab-case slug. The full directory name must be unused in both `docs/changes/now/` and `docs/changes/ended/` unless continuing the same active change.
- **Scope & non-goals**: State one change goal with its user value (or refactor improvement and preserved behavior), explicit non-goals, exact affected files under `docs/ontology/`, and the eventual move to `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/`.
- **Clarifications**: Ask only about missing information that affects the result, one blocking question at a time. Never invent high-impact product, security, compatibility, or data decisions. Mark unresolved high-impact items as `[NEEDS CLARIFICATION: <question>]` (use only for real pending decisions, never in template text).
- **Impact analysis**: When modifying or removing existing ontology elements, run `scripts/ontology-spec-check impact <ID...>` and record every affected downstream `O-*`, `REL-*`, `A-*`, `R-*`, and existing test under `## Impact analysis`. Note: state-transition `via` links mark the owning `O-*` as impacted without transitively pulling unrelated actions on that object.
- **User stories & scenarios**: Write at least one P1 user story (`US1`), independently implementable, testable, and demonstrable, with at least one concrete Given-When-Then acceptance scenario (`US1/S1`) listing targeted `A-*` / `R-*` IDs.
- **Ontology delta**:
  - **Interaction modeling**: For interactive UI changes—such as a page with multiple related or synchronized regions (e.g., filter bar + list + detail pane, canvas + inspector, or multi-step views sharing state)—modeling those interaction parts as `O-*`, their cross-region links as `REL-*`, user operations as `A-*`, and coordination/behavior constraints as `R-*` is recommended (still explicitly notifying the user for every new `O-*`).
  - Link every delta entry to `US1/S1` and include `### <ID>`, `Operation` (`add`, `modify`, or `remove`), `Target file`, `Stories`, `Acceptance scenarios`, `Before`, and `After`.
  - `Target file` MUST match the item's category (`docs/ontology/<category>.yaml` or `docs/ontology/<category>/<name>.yaml`) and, for `modify`/`remove`, match the existing canonical file; `scripts/ontology-spec-apply` uses it directly.
  - `add`: `Before: None`; `After:` full item YAML in a fenced `yaml` block. **When adding any new `O-*` object**, you MUST explicitly notify the user (ID, `name`, `summary`, target file, and why an existing object or `contract` rule does not suffice)—never bury a new `O-*` inside a proposal without an explicit callout.
  - `modify`: `Before:` exact current full item YAML (enables concurrent drift detection); `After:` exact final full item YAML.
  - `remove`: `Before:` exact current full item YAML; `After: None`. Verify the observable post-removal outcome via acceptance scenarios; represent any lasting replacement behavior with a separate `add` or `modify` entry.
  - Pure refactor: set `## Ontology delta` to `None` and list existing `A-*` / `R-*` IDs or observable invariants under `## Preservation checks`. Do not invent an ontology change.
- **Boundary checks**: Evaluate all five categories below, map each applicable case to the ontology model, and link it to an acceptance scenario or preservation check:
  - Empty or missing input (`Action.inputs[].required`, precondition/contract `R-*`)
  - Repeated action or idempotency (`Action.idempotency`)
  - Permission or ownership (`Action.actors`, authorization `R-*`)
  - Dependency failure (`Action.failure_modes`, policy/contract `R-*`)
  - Conflict with existing state or behavior (`Object.states.transitions`, invariant `R-*`)

## 3. Validate, commit start, and obtain approval

1. Replace all instructional placeholders before requesting approval (verification evidence may remain `Pending`).
2. Run `scripts/ontology-spec-check --delta <proposal.md>` to verify syntax, `Before` baselines, schema, state machines, and referential integrity (it also emits an explicit `NOTICE` for every newly added `O-*`). Optionally run `scripts/ontology-spec-export --format mermaid --delta <proposal.md>` to preview diagrams.
3. Draft the proposal in chat or at `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md` with `Status: draft`. As soon as `proposal.md` is first created on disk (draft or approved), run `scripts/ontology-spec-commit start <slug>` before implementation.
4. Obtain explicit approval for the complete scope (never treat silence, partial agreement, or section approval as full approval). If the proposal creates any new `O-*` object(s), explicitly highlight every new `O-*` (ID, `name`, `summary`, target file, and justification) in the approval request so the user confirms each new object directly. Do not implement while any `[NEEDS CLARIFICATION: ...]` remains.
5. After approval, set `Status: approved` without overwriting other active changes, and create approved `docs/constitution.md` only when missing. Commit approval updates via `scripts/ontology-spec-commit snapshot <slug> <description>`.

## Proposal template

````markdown
# Change: <change-slug>

Status: draft

Archive: Move `docs/changes/now/<yyyy-mm-dd>-<change-slug>/` to `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/` after verification and merge review pass, preserving this proposal and its evidence.

## Purpose

<State one change goal and its user value, or the refactor improvement and behavior to preserve.>

## Non-goals

- <State excluded behavior.>

## Affected ontology files

- `docs/ontology/<category>.yaml`

## Ontology delta

<Use None for a pure refactor; otherwise repeat the following entry for each ontology element change. Put complete whole-item YAML in fenced yaml blocks.>

### <O-* | REL-* | A-* | R-*>

Operation: <add | modify | remove>

Target file: `docs/ontology/<category>.yaml`

Stories: US1

Acceptance scenarios: US1/S1

Before: <None for add; for modify or remove, put the exact current whole-item YAML in a ```yaml fenced block on the next lines.>

After: <For add or modify, put the exact final whole-item YAML in a ```yaml fenced block on the next lines; for remove, use None.>

## Impact analysis

- Modified/removed targets: <None, or list IDs and output from `ontology-spec-check impact <ID...>`.>
- Affected downstream elements: <None, or list affected `O-*`, `REL-*`, `A-*`, `R-*`.>
- Existing tests impacted: <None, or list affected test files/cases.>

## User stories

### US1: <P1 title>

Priority: P1

As a <role>, I want <action>, so that <value>.

Independent verification: <Describe how to test and demonstrate this story alone.>

#### US1/S1 — <acceptance scenario name>

Targets: `<A-* and/or R-* IDs>`

Given <observable initial state>

When <user action or system event>

Then <observable result>

## Preservation checks

<For a pure refactor, list existing `A-*` / `R-*` IDs, or observable invariants when ontology entries are absent, and how each will be verified. Otherwise use None.>

## Boundary checks

Map each applicable case to the ontology model and link it to an acceptance scenario or preservation check.

- Empty or missing input: <not applicable, or `Action.inputs` / `R-*` and verification reference>.
- Repeated action or idempotency: <not applicable, or `Action.idempotency` and verification reference>.
- Permission or ownership: <not applicable, or `Action.actors` / authorization `R-*` and verification reference>.
- Dependency failure: <not applicable, or `Action.failure_modes` / `R-*` and verification reference>.
- Existing state or behavior conflict: <not applicable, or `Object.states.transitions` / invariant `R-*` and verification reference>.

## Clarifications

None.

## Verification evidence

Pending.

## TDD exceptions

None.

## Completion verification

Pending.

## Lessons learned

<Link relevant files under docs/lessons-learned/<topic-slug>/[outdated-]<failed-or-success>-<yyyy-mm-dd>-<attempt-slug>.md, or use None when there is no qualifying lesson.>
````
