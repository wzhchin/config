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
