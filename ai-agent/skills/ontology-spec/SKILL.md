---
name: ontology-spec
description: Initialize or maintain ontology-driven project specifications (objects, relations, actions, rules), change proposals, and reusable lessons under docs/. Use when explicitly requested or when starting a new project or application. In a repository already using Ontology Spec, also use for requested behavior changes or behavior-preserving refactors that need a change proposal, for continuing an active change, and when task work produces a qualifying reusable lesson.
---

# Ontology Spec

Turn one approved ontology change into verified code and a machine-checked canonical ontology.

## When to use

Use this skill in two phases:

- **Initialization:** Use it when explicitly requested, when starting a new project, or when building an application from scratch and a structured, machine-checkable domain ontology and rule set would establish the initial scope and acceptance criteria.
- **Ongoing work:** When a repository already uses the Ontology Spec layout, use it without requiring another explicit mention when a requested behavior change, removal, or behavior-preserving refactor should create or continue a change proposal; also use it when the current task produces a lesson that qualifies under **Record lessons while working**.

Existing `docs/ontology/`, `docs/changes/`, `docs/lessons-learned/`, or `docs/constitution.md` (with `docs/ontology/` or an Ontology Spec prompt in `AGENTS.md`) is evidence that the repository already uses Ontology Spec. Do not activate ongoing change work for answer-only, read-only, or status requests that do not propose or authorize a product or code change. Do not create empty change or lesson records merely because the layout exists.

For requested initialization, run `scripts/ontology-spec-init [project-directory]`. It uses the containing Git repository root when available, otherwise the given directory or current directory. The script creates the required `docs/` directories, creates a root `AGENTS.md` containing an idempotent Ontology Spec prompt when that file is absent, and adds the same prompt to an existing root `AGENTS.md` that does not already contain it.

## Keep project documents under docs

Use this layout relative to the project root, creating files and directories only when needed:

```text
docs/
├── constitution.md
├── ontology/
│   ├── objects.yaml        # or objects/<domain>.yaml when large
│   ├── relations.yaml      # or relations/<domain>.yaml when large
│   ├── actions.yaml        # or actions/<domain>.yaml when large
│   └── rules.yaml          # or rules/<domain>.yaml when large
├── changes/
│   ├── now/<yyyy-mm-dd>-<change-slug>/proposal.md
│   └── ended/<yyyy-mm-dd>-<change-slug>/proposal.md
└── lessons-learned/
    └── <topic-slug>/
        └── [outdated-]<failed-or-success>-<yyyy-mm-dd>-<attempt-slug>.md
```

Keep `docs/ontology/` as the single canonical source of truth for verified current domain semantics and observable behavior. Do not create a parallel `docs/specs/` directory.

Use [references/ontology-schema.md](references/ontology-schema.md) as the normative schema for the four ontology models:

- **Objects (`O-<kebab-slug>`)**: Domain entities, core attributes, and optional lifecycle state machines. Do not invent fake domain objects for UI widgets, CLI flags, or wire formats.
- **Relations (`REL-<kebab-slug>`)**: Named links between objects with cardinality and lifecycle ownership.
- **Actions (`A-<kebab-slug>`)**: Executable domain operations or public system entry points with actors, inputs, mutation mode (`read` or `write`), idempotency, confirmation gate, preconditions, effects, and failure modes.
- **Rules (`R-<kebab-slug>`)**: Machine-checkable invariants, preconditions, authorization checks, policies, derivations, and delivery/interface contracts (`kind: contract` with `surface`). Every rule carries a single-sentence observable `statement` with exactly one `MUST`.

Start with top-level files (`objects.yaml`, `relations.yaml`, `actions.yaml`, `rules.yaml`) and create only the files the project actually uses; a pure CLI or utility project may start with `rules.yaml` alone. Split any category into a subdirectory (`<category>/<domain>.yaml`) when a single file grows hard to navigate. `scripts/ontology-spec-check` loads both single files and subdirectories uniformly under one global ID namespace.

Use semantic lowercase kebab-case slugs after the type prefix (`O-`, `REL-`, `A-`, `R-`). Never use numbered IDs such as `O1` or `R1`. Keep existing IDs unless the approved change explicitly modifies or removes them.

Keep `Rule.applies_to` as the single source of truth linking rules to objects, relations, and actions. Do not duplicate rule lists inside `Action` definitions.

Keep active proposals and evidence in `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md`, using the proposal's creation date. `docs/ontology/` MUST always reflect verified current behavior: never pre-edit `docs/ontology/` for unverified work. Write proposed ontology edits under `## Ontology delta` in `proposal.md` and validate them in-memory with `scripts/ontology-spec-check --delta <proposal.md>` before merging.

After verification and merge review, move the entire change directory to `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/`, preserving its contents. Ended changes describe past work; current semantics belong in `docs/ontology/`.

Keep each concrete problem or task in its own `docs/lessons-learned/<topic-slug>/` directory and each qualifying attempt in its own Markdown file. Encode whether the attempt failed or succeeded, when its result was confirmed, whether it is outdated, and the attempted method in the filename; do not duplicate that metadata in the file. The optional `docs/constitution.md` contains only durable project-wide constraints.

## Preserve the approval gate

Inspect the target repository and its local instructions before proposing files.

Read `docs/constitution.md` when it exists and honor its applicable project constraints. Follow the governing instruction hierarchy if it conflicts with this skill; do not silently rewrite it.

Read every affected file under `docs/ontology/` and relevant lesson files under `docs/lessons-learned/<topic-slug>/` when they exist. Use earlier lessons to avoid repeating failed approaches under the same conditions.

This skill owns the general workflow. Use [references/constitution.md](references/constitution.md) only when a missing constitution would capture project-specific constraints worth retaining. Include those constraints in the proposal; do not copy this workflow into the project or create an empty constitution.

Establish the goal, non-goals, user value, affected ontology elements, boundaries, and observable behavior from the request and existing context. Ask only about missing information that affects the result.

Ask one blocking question at a time.

Mark unresolved high-impact information as `[NEEDS CLARIFICATION: <question>]`.

Prepare the complete proposal in the conversation or in `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md` with `Status: draft`. Before approval, file edits are limited to this proposal and factual lesson entries from authorized investigation; preserve other active changes and leave `docs/ontology/` untouched.

Obtain approval for the complete scope before implementation. Reuse explicit approval already given for that scope, including approval of a final revision; a new turn or workflow stage does not require renewed approval.

Do not treat silence, partial agreement, or approval of one section as approval of the complete draft.

Reopen approval only for changes to behavior, ontology semantics, scope, acceptance criteria, or high-impact decisions that the user has not already authorized. Set the proposal back to `draft` and pause affected implementation until those changes are approved. Wording corrections, evidence updates, and implementation choices within the approved scope do not reopen approval.

Do not start implementation while an unresolved clarification remains. Use clarification markers only for actual pending decisions, never in template instructions or examples copied into a change.

## Draft one change

Use [references/change-spec.md](references/change-spec.md) as the change format.

Before drafting a new change, check both `docs/changes/now/` and the current branch's Git history for unfinished changes. Read available proposals under `now/`. In history, match each `spec: <slug>(<abbr>) start` commit with a later `spec: <slug> finished` commit for the same change directory; use the changed paths to distinguish reused slugs. Treat a directory under `now/` or a start commit without a matching finish as unfinished. If the directory and history disagree, report the discrepancy instead of assuming the change is complete.

If the request continues an unfinished change with an available proposal, use that proposal. If its proposal is missing, report the discrepancy and resolve it before continuing. If the request starts a different change while any unfinished change exists, tell the user which changes are unfinished before creating files and suggest using a separate Git worktree to continue the new change. Preserve the existing changes' files and commits.

Name a new change directory `<yyyy-mm-dd>-<change-slug>`, using the proposal's creation date and a short kebab-case slug. The full directory name must be unused in both `docs/changes/now/` and `docs/changes/ended/`, unless continuing the same active change.

List the exact affected files under `docs/ontology/` in the proposal.

State one change purpose with one goal and its user value. For a pure refactor, state the improvement and the behavior that must remain unchanged.

State explicit non-goals.

When modifying or removing existing ontology elements, run `scripts/ontology-spec-check impact <ID...>` against `docs/ontology/` and record every affected downstream `O-*`, `REL-*`, `A-*`, `R-*`, and existing test under `## Impact analysis`.

Write at least one P1 user story.

Make each user story independently implementable, testable, and demonstrable.

Give each user story at least one concrete Given-When-Then acceptance scenario. Identify change-local stories and scenarios as `US1` and `US1/S1`, and list the targeted `A-*` / `R-*` IDs on each scenario.

Write every rule `statement` as one observable behavior with exactly one `MUST`. Include any condition that changes the result in the same normative sentence so the rule remains testable without its change record. Split distinct observable outcomes into separate rules.

Give every ontology delta entry at least one acceptance scenario and reference its `US1/S1` ID.

For each ontology delta entry under `## Ontology delta`, identify the target ID (`### <ID>`), `Operation` (`add`, `modify`, or `remove`), `Target file`, `Stories`, and `Acceptance scenarios`:

- For `modify` or `remove`, put the exact current whole-item YAML under `Before:` in a fenced `yaml` code block. For `add`, use `Before: None`. This baseline identifies the approved replacement and lets `ontology-spec-check --delta` detect concurrent drift.
- For `add` or `modify`, put the exact final whole-item YAML under `After:` in a fenced `yaml` code block. For `remove`, use `After: None`.
- A `remove` entry uses acceptance scenarios to specify and verify the observable outcome after removal. Represent any lasting replacement behavior with a separate `add` or `modify` entry.
- For a pure refactor, set `## Ontology delta` to `None` and list the existing `A-*` / `R-*` IDs or observable invariants under `## Preservation checks`. Do not invent an ontology change to fit the template.

Check these boundary categories, map each applicable case to the ontology model, and link it to an acceptance scenario or preservation check:

- Empty or missing input (`Action.inputs[].required` and precondition/contract `R-*`).
- Repeated action or idempotency (`Action.idempotency`).
- Permission or ownership (`Action.actors` and authorization `R-*`).
- Dependency failure (`Action.failure_modes` and policy/contract `R-*`).
- Conflict with existing state or behavior (`Object.states.transitions` and invariant `R-*`).

Do not invent a high-impact product, security, compatibility, or data decision.

Do not put implementation details, database schemas, architecture, task lists, or terminal transcripts into ontology items.

Run `scripts/ontology-spec-check --delta <proposal.md>` before requesting approval to confirm the proposed ontology delta parses cleanly, matches current `Before` baselines, and satisfies all schema, state-machine, and referential integrity checks. Optionally run `scripts/ontology-spec-export --format mermaid --delta <proposal.md>` to preview diagrams for review.

Replace instructional placeholders before requesting approval; verification evidence may remain `Pending` until execution.

After approval, create or update the proposal at `docs/changes/now/<yyyy-mm-dd>-<change-slug>/proposal.md` with `Status: approved`, without overwriting another active change. Include its eventual move to `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/` in the approved scope.

Create the approved `docs/constitution.md` only when it is missing.

## Commit a change

Run the bundled [scripts/ontology-spec-commit](scripts/ontology-spec-commit) with the target Git repository as the current directory; use the script's path in this skill directory. Pass the change slug without its date prefix. The script derives `abbr` from the first letter of each slug word, so `partial-refund` becomes `pr`.

As soon as the change proposal is first created on disk, run `scripts/ontology-spec-commit start <slug>` before implementation. This applies whether the first on-disk proposal is draft or approved. The script requires a new or modified proposal under `docs/changes/now/` and commits it as `spec: <slug>(<abbr>) start`.

For partial work, stage only the intended files and run `scripts/ontology-spec-commit snapshot <slug> [description]`. It commits the staged files as `<abbr>: <description>`; without a description, it uses `snapshot`. Use a specific description when one is available. Commit approval updates, implementation, tests, verification evidence, and canonical ontology updates through snapshots as they occur.

After completion verification and ontology merge, set the proposal to `Status: completed` and run `scripts/ontology-spec-commit end <slug>`. It requires that status, moves the change directory to `docs/changes/ended/`, and commits the move as `spec: <slug> finished`. It leaves unrelated staged changes out of the finished commit.

## Implement one vertical slice

Use RED-GREEN-REFACTOR for new or changed behavior, including the observable outcome of a removal. For work that only preserves behavior, use the refactor path below.

Select the highest-priority unfinished acceptance scenario.

Execute one RED-GREEN-REFACTOR slice before starting the next acceptance scenario.

### RED

Write one minimal automated test for one observable behavior.

Tag every test with the exact `A-*` and `R-*` IDs it verifies (in the test name, docstring, comment, or test fixture) so `scripts/ontology-spec-check --trace` can verify coverage automatically.

Test through a public interface.

Mock only an external system boundary when real integration is impractical.

Run the narrow test.

Confirm that it fails because the specified behavior is absent.

If the test passes immediately, check that it exercises the intended scenario. If the behavior already exists, record that evidence and make no unnecessary product change; do not manufacture a failure.

If the test errors for an unrelated reason, fix the test setup and rerun it.

For a defect, make the test reproduce the defect before changing product code.

### GREEN

Write only the product code required to pass the current test.

Do not add behavior for later acceptance scenarios.

Update or retire tests for behavior explicitly replaced or removed by the approved scope; preserve coverage of unaffected behavior.

Run the narrow test.

Run the related test set.

### REFACTOR

Refactor only while all related tests pass.

Remove duplication or improve structure and names without adding behavior.

Rerun the related test set after each refactor step.

Record concise RED, GREEN, and REFACTOR evidence in the active change proposal.

Link evidence to the acceptance-scenario ID and its targeted `A-*` / `R-*` IDs, including test path and name, commands, expected failure when applicable, and observed results. Explain when existing behavior makes RED unnecessary; record refactoring as not needed when no refactor was performed.

Repeat the cycle for the next acceptance scenario.

## Verify a behavior-preserving refactor

Identify the affected public behavior (`A-*` / `R-*`) and run its related tests before changing product code. Add characterization tests first when coverage is missing; tag them with the verified `A-*` / `R-*` IDs. These tests document existing behavior and may pass immediately.

With a passing baseline, make the refactor and rerun the related tests. Record the preservation checks, test paths, commands, and before-and-after results. No failing test or TDD exception is required solely because the work preserves behavior.

If a check exposes a defect or the planned work changes observable behavior, separate that behavior change, obtain any missing scope approval, and use the RED-GREEN path for it.

## Control TDD exceptions

Allow a TDD exception only for a throwaway prototype, generated code, or a pure configuration change.

Require explicit user approval for the exception, reusing approval already given for the same scope. Behavior-preserving refactors follow their own verification path above and are not TDD exceptions.

Record its scope (including exempted `A-*` / `R-*` IDs), reason, and reproducible alternative verification in the active change proposal. When running `scripts/ontology-spec-check --trace`, pass `--ignore <ID>` only for explicitly approved exceptions.

Reject "testing is difficult" and "time is short" as exception reasons.

## Record lessons while working

Use [references/lessons-learned.md](references/lessons-learned.md) when creating `docs/lessons-learned/<topic-slug>/[outdated-]<failed-or-success>-<yyyy-mm-dd>-<attempt-slug>.md`. Use a topic slug that describes one concrete problem or task and an attempt slug that describes the method tried. Set the outcome to `failed` or `success` and use the date when that result was confirmed. Multiple attempts may share a date, but every full path must be unique; choose a more specific attempt slug rather than overwriting another note.

Record a failed or successful attempt when it produces reusable knowledge. Keep failed notes when a later approach succeeds. Do not record routine activity with no reusable lesson or expected RED test failures.

Do not add YAML frontmatter, a topic index, or fields that repeat metadata encoded by the path. Structure each note as Context and goal, Attempt, Outcome and evidence, Applicability, and Lesson. State the conditions under which the result applies, the evidence for the observed outcome, and what to repeat or avoid. Preserve useful reasoning without copying terminal transcripts, secrets, or routine activity logs.

When a note is no longer applicable, keep its contents and rename it by adding the `outdated-` prefix. Update repository references to the renamed path. Keep execution evidence in the active change as well; a lesson note does not replace acceptance verification.

## Verify completion

Run fresh verification in the current turn.

Confirm all of these conditions:

- The current scope is approved and no unresolved clarification remains.
- Every acceptance scenario and preservation check passes.
- Every applicable boundary has a defined result in the ontology and tests.
- Every changed behavior has an automated test tagged with its `A-*` / `R-*` IDs unless an approved exception covers it.
- `scripts/ontology-spec-check --delta <proposal.md>` passes with zero errors.
- `scripts/ontology-spec-check --delta <proposal.md> --trace <tests-dir>` reports zero uncovered `A-*` / `R-*` IDs (excluding approved `--ignore` exceptions).
- The relevant tests pass.
- The project standard checks pass when the project defines them.
- The implementation does not add a stated non-goal.
- The observed behavior matches the approved change proposal.

If any condition fails, stop the merge and keep the active change.

Do not report completion from old output, inference, or a prior conversation.

## Merge canonical ontology

Reread the active change proposal and every affected file under `docs/ontology/` immediately before the merge.

Run `scripts/ontology-spec-check --delta <proposal.md>` right before editing `docs/ontology/` to verify that every `modify` and `remove` `Before` baseline still matches the current canonical YAML semantically and no `add` ID collides.

If a target has changed since approval, a new ID collides, or the merge reveals an unapproved conflict, pause the affected merge. Resolve it within existing authorization where possible; ask only for a decision not already authorized. Preserve unrelated intervening changes.

Edit the target YAML files under `docs/ontology/` directly so human comments, formatting, and field ordering are preserved. Create a new file under `docs/ontology/` only when listed in `Affected ontology files` and `Target file`.

Apply each `add`, `modify`, or `remove` to its identified item. For `add` and `modify`, merge the approved `After` YAML item. For `remove`, remove only the approved item. Preserve IDs for retained items.

Do not merge the change purpose, non-goals, impact analysis, user stories, Given-When-Then acceptance scenarios, boundary checklists, local IDs (`US1`, `US1/S1`), status, clarification markers, implementation notes, test commands, test output, or TDD evidence into `docs/ontology/`.

When `## Ontology delta` is `None`, as in a pure refactor, leave `docs/ontology/` unchanged and review the preservation evidence before archiving the change.

After editing `docs/ontology/`, run fresh `scripts/ontology-spec-check` (without `--delta`) and `scripts/ontology-spec-check --trace <tests-dir>` to verify the real canonical ontology passes all schema, state-machine, referential, and traceability checks.

Review the merged ontology against the verified behavior.

## Archive the completed change

After verification and merge review pass, finish any qualifying lesson entries, commit any final `docs/ontology/` updates in a snapshot, and set the change proposal to `Status: completed`. Run `scripts/ontology-spec-commit end <change-slug>` to move the exact `docs/changes/now/<yyyy-mm-dd>-<change-slug>/` directory to `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/` and commit it; preserve the proposal, evidence, and any supporting files.

Check the destination before moving and never overwrite an existing ended change. If it is occupied, keep the active change and resolve a distinct destination within the authorized scope. Keep blocked or unverified changes under `now/`.

Confirm the completed files exist at the destination and update affected document links to the ended path. Do not delete the change records after archiving.

Report the updated ontology paths, fresh check/trace and test results, ended change path, and any lesson files written.
