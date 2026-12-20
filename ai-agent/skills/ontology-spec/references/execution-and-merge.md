# Execution, Verification, Merge, and Archive Reference

Follow this guide after a change proposal reaches `Status: approved` with zero unresolved clarifications.

## 1. Implement one vertical slice (behavior changes and removals)

Use RED-GREEN-REFACTOR for every new, modified, or removed observable behavior. Pick the highest-priority unfinished acceptance scenario and complete one full slice before starting the next.

- **RED**:
  - Write one minimal automated test for one observable behavior through a public interface. Mock only an external system boundary when real integration is impractical.
  - Tag every test with the exact `A-*` and `R-*` IDs it verifies (in the test name, docstring, comment, or fixture) so `scripts/ontology-spec-check --trace` can verify coverage.
  - Run the narrow test and confirm it fails because the specified behavior is absent (for defects, reproduce the defect first). Fix unrelated test-setup errors and rerun. If the test passes immediately, verify it actually exercises the scenario; if the behavior already exists, record that evidence and make no unnecessary product change (never manufacture a failure).
- **GREEN**:
  - Write only the product code needed to pass the current test; do not add behavior for later scenarios.
  - Update or retire tests for behavior explicitly replaced or removed by the approved scope while preserving coverage of unaffected behavior.
  - Run the narrow test, then the related test set.
- **REFACTOR**:
  - Refactor only while all related tests pass—remove duplication or improve structure/names without adding behavior, rerunning related tests after each step.
- **Evidence & snapshots**:
  - Record concise RED, GREEN, and REFACTOR evidence in `proposal.md` linked to the scenario ID (`US#/S#`) and targeted `A-*` / `R-*` IDs: test path and name, commands, expected failure (or why RED was unnecessary), observed results, and whether refactoring was needed.
  - Stage intended files and commit milestones with `scripts/ontology-spec-commit snapshot <slug> [description]` (use a specific description when available).

## 2. Verify a behavior-preserving refactor

For work that preserves existing observable behavior:

1. Identify affected public behavior (`A-*` / `R-*`) and run its related tests before changing product code. Add `A-*` / `R-*`-tagged characterization tests first when coverage is missing (these may pass immediately).
2. Refactor on a passing baseline and rerun the related tests.
3. Record preservation checks, test paths, commands, and before/after results in `proposal.md` (for Standard changes) or in the final report (for Lightweight fast-track). No failing test or TDD exception is required.
4. If verification exposes a defect or requires an observable behavior change, separate that behavior change, obtain any missing scope approval, and implement it via the RED-GREEN path above.

## 2b. Lightweight fast-track (no ontology change)

Use this path when the task does **not** add, modify, or remove any element in `docs/ontology/` and involves no cross-module architectural shift or unresolved high-impact decision:

- **Spec-preserving bugfix** (code violates an existing `A-*` / `R-*` in `docs/ontology/`):
  1. Identify the governing existing `A-*` / `R-*` IDs and confirm `docs/ontology/` already specifies the expected behavior.
  2. Follow RED-GREEN-REFACTOR with a narrow regression test tagged with those `A-*` / `R-*` IDs.
- **Localized behavior-preserving refactor**:
  1. Follow Section 2 on a passing baseline without creating a `proposal.md`.
- **Completion & commit**:
  - Run fresh `scripts/ontology-spec-check` (with `--trace` where applicable) and relevant automated tests, then commit normally (no `ontology-spec-commit start/end` required).
- **Escalation rule**: If you discover the ontology itself is missing, wrong, or needs updating, stop fast-track immediately and open a Standard change proposal.

## 3. Control TDD exceptions

- Allowed **only** for a throwaway prototype, generated code, or a pure configuration change. Reject "testing is difficult" and "time is short".
- Require explicit user approval (reusing approval already given for the same scope). Behavior-preserving refactors use Section 2 and are not TDD exceptions.
- Record exempted `A-*` / `R-*` IDs, reason, and reproducible alternative verification in `proposal.md`. Pass `--ignore <ID>` to `scripts/ontology-spec-check --trace` only for approved exceptions.

## 4. Verify completion

Run fresh verification in the current turn (never report completion from stale output, inference, or a prior conversation). Confirm every item before merging:

- Scope is approved and no `[NEEDS CLARIFICATION: ...]` remains.
- Every acceptance scenario and preservation check passes.
- Every applicable boundary has a defined result in the ontology and tests.
- Every changed behavior has an automated test tagged with its `A-*` / `R-*` IDs (unless covered by an approved TDD exception).
- `scripts/ontology-spec-check --delta <proposal.md>` exits with zero errors.
- `scripts/ontology-spec-check --delta <proposal.md> --trace <path-or-glob>` (repeatable for multiple test dirs or colocated test globs such as `'src/**/*_test.go'`) reports zero uncovered `A-*` / `R-*` IDs (excluding approved `--ignore` exceptions). Review any unknown trace ID warnings (or enforce with `--strict-trace`).
- Relevant tests and project standard checks (when defined) pass.
- No stated non-goal was added, and observed behavior matches the approved proposal.

If any condition fails, stop the merge and keep the change under `docs/changes/now/`.

## 5. Merge canonical ontology

1. Reread the active `proposal.md` and every affected file under `docs/ontology/` immediately before merging.
2. Run `scripts/ontology-spec-check --delta <proposal.md>` right before merging to confirm every `modify`/`remove` `Before` baseline still matches canonical YAML and no `add` ID collides. If a target drifted, an ID collides, or an unapproved conflict appears, pause the affected merge, resolve within existing authorization or ask for unapproved decisions, and preserve unrelated intervening changes.
3. When `## Ontology delta` is `None` (pure refactor), leave `docs/ontology/` unchanged and review preservation evidence before archiving.
4. Otherwise, apply the approved delta with `scripts/ontology-spec-apply <proposal.md>` (use `--dry-run` first if desired). It validates baselines, atomically applies `add`/`modify`/`remove` to each `Target file` while preserving comments and untouched items, emits an explicit `NOTICE` for every newly created `O-*` object, and verifies post-write parity (rolling back on mismatch).
   - If you edit `docs/ontology/` manually instead, run `scripts/ontology-spec-check --verify-merged <proposal.md>` afterward to prove canonical YAML exactly matches the approved `After` items and removals, and confirm any newly created `O-*` object was explicitly notified to and approved by the user.
5. **Never merge change metadata** into `docs/ontology/`: exclude change purpose, non-goals, impact analysis, user stories, Given-When-Then scenarios, boundary checklists, `US#`/`S#` IDs, status, clarifications, implementation notes, test commands/output, and TDD evidence.
6. Run fresh `scripts/ontology-spec-check --verify-merged <proposal.md>` and `scripts/ontology-spec-check --trace <path-or-glob>`, then review the merged ontology against verified behavior.

## 6. Archive the completed change

1. Finish any qualifying lesson notes (see [lessons-learned.md](lessons-learned.md)) and commit final `docs/ontology/` and evidence updates in a snapshot.
2. Verify `docs/changes/ended/<yyyy-mm-dd>-<change-slug>/` is unoccupied—never overwrite an existing ended change (if occupied, keep the active change and resolve a distinct destination within authorized scope; keep blocked or unverified changes under `now/`).
3. Set `Status: completed` in `proposal.md` and run `scripts/ontology-spec-commit end <change-slug>` (moves the active directory to `ended/`, preserving all contents, and commits `spec: <slug> finished` while leaving unrelated staged changes untouched).
4. Confirm files exist at the destination and update affected repository links to the `ended/` path. Never delete ended change records.
5. Report: updated ontology paths, any newly created `O-*` objects (explicitly highlighted with ID, `name`, and target file), fresh check/trace and test results, ended change path, and any lesson files written.
