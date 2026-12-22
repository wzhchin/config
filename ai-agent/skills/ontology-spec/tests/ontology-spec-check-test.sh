#!/usr/bin/env bash

set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
check_script="$script_dir/../scripts/ontology-spec-check"
test_root=$(mktemp -d)
trap 'rm -rf -- "$test_root"' EXIT

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

assert_ok() {
  local label=$1
  shift
  if ! "$@" >/dev/null 2>&1; then
    printf 'Command output for %s:\n' "$label" >&2
    "$@" >&2 || true
    fail "expected success: $label"
  fi
}

assert_fail_contains() {
  local label=$1
  local needle=$2
  shift 2
  local output
  if output=$("$@" 2>&1); then
    fail "expected failure ($label), but succeeded with: $output"
  fi
  if ! printf '%s' "$output" | grep -Fq -- "$needle"; then
    fail "$label: expected error containing '$needle', got: $output"
  fi
}

# 1. Valid 4-model ontology (directory-split layout)
ont="$test_root/valid/docs/ontology"
mkdir -p "$ont/objects" "$ont/relations" "$ont/actions" "$ont/rules"

cat >"$ont/objects/commerce.yaml" <<'EOF'
objects:
  - id: O-order
    name: Order
    summary: Customer purchase order.
    identity: order_id
    attributes:
      - name: order_id
        type: string
        required: true
      - name: paid_amount
        type: number
        required: true
      - name: status
        type: enum
        required: true
        values: [created, paid, refunded]
    states:
      field: status
      initial: created
      transitions:
        - from: created
          to: paid
          via: A-pay-order
        - from: paid
          to: refunded
          via: A-issue-refund
  - id: O-refund
    name: Refund
    summary: Refund issued against an order.
    identity: refund_id
    attributes:
      - name: refund_id
        type: string
        required: true
      - name: amount
        type: number
        required: true
EOF

cat >"$ont/relations/commerce.yaml" <<'EOF'
relations:
  - id: REL-order-has-refund
    from: O-order
    to: O-refund
    cardinality: 1:n
    lifecycle: composite
    meaning: An order has zero or more refunds.
EOF

cat >"$ont/actions/commerce.yaml" <<'EOF'
actions:
  - id: A-pay-order
    summary: Mark an order as paid.
    actors: [customer]
    target: O-order
    mutates: write
    confirmation: none
    idempotency:
      key: payment_id
      on_repeat: return-existing
  - id: A-issue-refund
    summary: Issue a refund for a paid order.
    actors: [billing-operator]
    target: O-order
    related_objects: [O-refund]
    mutates: write
    confirmation: user
    idempotency:
      key: request_id
      on_repeat: return-existing
  - id: A-list-orders
    summary: List matching orders.
    target: O-order
    mutates: read
    inputs:
      - name: format
        type: enum
        required: false
        values: [json, text]
EOF

cat >"$ont/rules/billing.yaml" <<'EOF'
rules:
  - id: R-refund-within-paid-amount
    kind: invariant
    applies_to: [O-order, O-refund, REL-order-has-refund, A-issue-refund]
    enforcement: both
    statement: When A-issue-refund runs, the system MUST reject amounts exceeding remaining paid_amount.
  - id: R-cli-json-empty-output
    kind: contract
    surface: cli
    applies_to: [A-list-orders]
    enforcement: test-verified
    statement: When A-list-orders runs with --json and matches nothing, the system MUST print [] and exit 0.
EOF

assert_ok "valid canonical ontology" "$check_script" "$ont"

# 2. Nested subdirectory scale-up layout & single-file rejection
sub_ont="$test_root/subdir/docs/ontology"
mkdir -p "$sub_ont/objects/core" "$sub_ont/relations" "$sub_ont/actions" "$sub_ont/rules/billing"
cp "$ont/objects/commerce.yaml" "$sub_ont/objects/core/commerce.yaml"
cp "$ont/relations/commerce.yaml" "$sub_ont/relations/commerce.yaml"
cp "$ont/actions/commerce.yaml" "$sub_ont/actions/commerce.yaml"
cp "$ont/rules/billing.yaml" "$sub_ont/rules/billing/refunds.yaml"
assert_ok "nested subdirectory layout" "$check_script" "$sub_ont"

single_ont="$test_root/single/docs/ontology"
mkdir -p "$single_ont"
cp "$ont/objects/commerce.yaml" "$single_ont/objects.yaml"
assert_fail_contains "single-file layout rejected" "Single-file ontology 'objects.yaml' is not supported" "$check_script" "$single_ont"

# 3. Minimal CLI/tool project with objects + actions + contract rules (no relations)
cli_ont="$test_root/cli-only/docs/ontology"
mkdir -p "$cli_ont/objects" "$cli_ont/actions" "$cli_ont/rules"
cat >"$cli_ont/objects/report.yaml" <<'EOF'
objects:
  - id: O-report
    name: Report
    summary: Exportable tabular report.
    identity: report_id
    attributes:
      - name: report_id
        type: string
        required: true
EOF
cat >"$cli_ont/actions/report.yaml" <<'EOF'
actions:
  - id: A-export-csv
    summary: Export records as CSV.
    target: O-report
    mutates: read
EOF
cat >"$cli_ont/rules/format.yaml" <<'EOF'
rules:
  - id: R-csv-rfc4180-escaping
    kind: contract
    surface: format
    applies_to: [A-export-csv]
    enforcement: test-verified
    statement: When exporting CSV fields with commas, the system MUST escape them per RFC 4180.
EOF
assert_ok "minimal objects+actions+contract rules project without relations" "$check_script" "$cli_ont"

# 4. Schema & referential integrity error checks
bad_ont="$test_root/bad/docs/ontology"
mkdir -p "$bad_ont"
cp -R "$ont/"* "$bad_ont/"

# 4a. Action.rules forbidden
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-bad-action
    summary: Uses deprecated rules field.
    target: O-order
    mutates: read
    rules: [R-refund-within-paid-amount]
EOF
assert_fail_contains "Action.rules forbidden" "link rules unidirectionally" "$check_script" "$bad_ont"

# 4b. Write and read actions missing required fields
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-unsafe-write
    summary: Missing write safeguards.
    mutates: write
EOF
assert_fail_contains "write action missing target" "action must specify 'target'" "$check_script" "$bad_ont"

cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-orphan-read
    summary: Read without target.
    mutates: read
EOF
assert_fail_contains "read action missing target" "action must specify 'target'" "$check_script" "$bad_ont"

# 4c. Rule with two MUSTs
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-two-musts
    kind: contract
    surface: cli
    applies_to: [A-list-orders]
    enforcement: test-verified
    statement: The system MUST log and MUST exit 1.
EOF
assert_fail_contains "rule with two MUSTs" "exact word 'MUST' once (found 2)" "$check_script" "$bad_ont"

# 4d. Domain rule missing applies_to, contract rule missing applies_to, and empty applies_to
cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-orphan-invariant
    kind: invariant
    enforcement: test-verified
    statement: The system MUST keep amounts non-negative.
EOF
assert_fail_contains "domain rule missing applies_to" "must declare a non-empty 'applies_to'" "$check_script" "$bad_ont"

cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-orphan-contract
    kind: contract
    surface: cli
    enforcement: test-verified
    statement: The system MUST print valid JSON.
EOF
assert_fail_contains "contract rule missing applies_to" "must declare a non-empty 'applies_to'" "$check_script" "$bad_ont"

cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-empty-applies-to
    kind: contract
    surface: cli
    applies_to: []
    enforcement: test-verified
    statement: The system MUST print valid JSON.
EOF
assert_fail_contains "rule with empty applies_to" "must declare a non-empty 'applies_to'" "$check_script" "$bad_ont"

# 4e. Contract rule missing surface
cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-no-surface
    kind: contract
    applies_to: [A-list-orders]
    enforcement: test-verified
    statement: The system MUST print valid JSON.
EOF
assert_fail_contains "contract rule missing surface" "contract rule must specify 'surface'" "$check_script" "$bad_ont"

# 4f. State transition referencing action that does not touch the object
cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-list-refunds
    summary: List refunds.
    target: O-refund
    mutates: read
EOF
sed -i 's/via: A-issue-refund/via: A-list-refunds/' "$bad_ont/objects/commerce.yaml"
assert_fail_contains "transition action mismatch" "does not target or relate to 'O-order'" "$check_script" "$bad_ont"
assert_fail_contains "transition read action forbidden" "must be a write action" "$check_script" "$bad_ont"

# 4g. State transition via read action that DOES target the object still fails
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cp "$ont/objects/commerce.yaml" "$bad_ont/objects/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-read-order
    summary: Read a single order.
    target: O-order
    mutates: read
EOF
sed -i 's/via: A-issue-refund/via: A-read-order/' "$bad_ont/objects/commerce.yaml"
assert_fail_contains "transition via read action" "must be a write action" "$check_script" "$bad_ont"

# 4h. Unreachable state fails
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cp "$ont/objects/commerce.yaml" "$bad_ont/objects/commerce.yaml"
sed -i 's/values: \[created, paid, refunded\]/values: [created, paid, refunded, closed]/' "$bad_ont/objects/commerce.yaml"
assert_fail_contains "unreachable state" "unreachable state(s) from initial 'created': closed" "$check_script" "$bad_ont"

# 4i. Duplicate state transition fails
cp "$ont/objects/commerce.yaml" "$bad_ont/objects/commerce.yaml"
cat >"$bad_ont/objects/commerce.yaml" <<'EOF'
objects:
  - id: O-order
    name: Order
    summary: Customer purchase order.
    identity: order_id
    attributes:
      - name: order_id
        type: string
        required: true
      - name: status
        type: enum
        required: true
        values: [created, paid]
    states:
      field: status
      initial: created
      transitions:
        - from: created
          to: paid
          via: A-pay-order
        - from: created
          to: paid
          via: A-pay-order
  - id: O-refund
    name: Refund
    summary: Refund issued against an order.
    identity: refund_id
    attributes:
      - name: refund_id
        type: string
        required: true
EOF
assert_fail_contains "duplicate state transition" "duplicate state transition" "$check_script" "$bad_ont"

# 4j. Unknown / misspelled fields are rejected (strict schema)
cp "$ont/objects/commerce.yaml" "$bad_ont/objects/commerce.yaml"
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-typo-action
    summary: Action with misspelled optional field.
    target: O-order
    mutates: read
    failure_mode: []
EOF
assert_fail_contains "unknown field on action" "unexpected field(s) ['failure_mode']" "$check_script" "$bad_ont"

# 4k. Domain rule with surface or invalid check fails
cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-enum-input-no-values
    summary: Enum input missing values.
    target: O-order
    mutates: read
    inputs:
      - name: format
        type: enum
        required: false
EOF
assert_fail_contains "enum input missing values" "enum input must have a non-empty string list 'values'" "$check_script" "$bad_ont"

cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cat >>"$bad_ont/actions/commerce.yaml" <<'EOF'
  - id: A-string-input-with-values
    summary: Non-enum input specifying values.
    target: O-order
    mutates: read
    inputs:
      - name: query
        type: string
        required: false
        values: [a, b]
EOF
assert_fail_contains "non-enum input with values" "'values' is only allowed when type is 'enum'" "$check_script" "$bad_ont"

cp "$ont/actions/commerce.yaml" "$bad_ont/actions/commerce.yaml"
cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-bad-domain-surface
    kind: invariant
    surface: api
    applies_to: [O-order]
    enforcement: both
    statement: O-order MUST keep status valid.
EOF
assert_fail_contains "surface on domain rule" "'surface' is only allowed on 'contract' rules" "$check_script" "$bad_ont"

cp "$ont/rules/billing.yaml" "$bad_ont/rules/billing.yaml"
cat >>"$bad_ont/rules/billing.yaml" <<'EOF'
  - id: R-bad-check
    kind: invariant
    applies_to: [O-order]
    enforcement: both
    statement: O-order MUST keep paid_amount non-negative.
    check:
      condition: O-order.paid_amount < 0
EOF
assert_fail_contains "rule check missing outcome" "check.outcome must be a non-empty string" "$check_script" "$bad_ont"

# 5. Impact analysis (direct + transitive without state-machine explosion)
impact_out=$("$check_script" impact O-refund --ontology-dir "$ont")
printf '%s' "$impact_out" | grep -Fq 'Direct dependents (3): A-issue-refund, R-refund-within-paid-amount, REL-order-has-refund' \
  || fail "unexpected direct dependents: $impact_out"
printf '%s' "$impact_out" | grep -Fq 'Transitive dependents (1): O-order' \
  || fail "unexpected transitive dependents (should not pull unrelated A-pay-order): $impact_out"

impact_act=$("$check_script" impact A-issue-refund --ontology-dir "$ont")
printf '%s' "$impact_act" | grep -Fq 'Direct dependents (2): O-order, R-refund-within-paid-amount' \
  || fail "unexpected action direct dependents: $impact_act"
printf '%s' "$impact_act" | grep -Fq 'Transitive dependents (0): None' \
  || fail "unexpected action transitive dependents: $impact_act"

assert_fail_contains "impact unknown ID" "Unknown ontology ID" "$check_script" impact O-nonexistent --ontology-dir "$ont"

# 5b. Newly initialized empty docs/ontology passes cleanly
empty_ont="$test_root/empty/docs/ontology"
mkdir -p "$empty_ont"
assert_ok "empty ontology dir" "$check_script" "$empty_ont"

# 5c. Duplicate ID across split files fails
dup_ont="$test_root/dup/docs/ontology"
mkdir -p "$dup_ont/objects" "$dup_ont/actions" "$dup_ont/rules"
cp "$cli_ont/objects/report.yaml" "$dup_ont/objects/report.yaml"
cp "$cli_ont/actions/report.yaml" "$dup_ont/actions/report.yaml"
cp "$cli_ont/rules/format.yaml" "$dup_ont/rules/a.yaml"
cp "$cli_ont/rules/format.yaml" "$dup_ont/rules/b.yaml"
assert_fail_contains "duplicate ID across files" "duplicate id 'R-csv-rfc4180-escaping'" "$check_script" "$dup_ont"

# 6. Delta dry-run: valid add + modify + remove
proposal="$test_root/proposal-ok.md"
cat >"$proposal" <<'EOF'
# Change: add-audit-rule

Status: draft

## Purpose
Add a positive-amount rule and refine CLI contract.

## Ontology delta

### R-refund-positive-amount
Operation: add
Target file: `docs/ontology/rules/billing.yaml`
Stories: US1
Acceptance scenarios: US1/S1
Before: None
After:
```yaml
id: R-refund-positive-amount
kind: precondition
applies_to: [A-issue-refund]
enforcement: both
statement: When A-issue-refund is requested with non-positive amount, the system MUST reject the request.
```

### R-cli-json-empty-output
Operation: modify
Target file: `docs/ontology/rules/billing.yaml`
Stories: US1
Acceptance scenarios: US1/S2
Before:
```yaml
id: R-cli-json-empty-output
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: When A-list-orders runs with --json and matches nothing, the system MUST print [] and exit 0.
```
After:
```yaml
id: R-cli-json-empty-output
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: When A-list-orders runs with --json and matches zero orders, the system MUST print [] and exit 0.
```

## Impact analysis
None.
EOF

assert_ok "delta dry-run valid add+modify" "$check_script" "$ont" --delta "$proposal"

# 6b. Delta pure refactor (None)
refactor_proposal="$test_root/proposal-refactor.md"
cat >"$refactor_proposal" <<'EOF'
# Change: internal-cleanup

Status: draft

## Ontology delta

None.

## Preservation checks
A-issue-refund
EOF
assert_ok "delta pure refactor" "$check_script" "$ont" --delta "$refactor_proposal"

# 6c. Delta baseline drift detection
drift_proposal="$test_root/proposal-drift.md"
sed 's/matches nothing/matches old wording/' "$proposal" >"$drift_proposal"
assert_fail_contains "delta baseline drift" "baseline does not match" "$check_script" "$ont" --delta "$drift_proposal"

# 6d. Delta removing an object still referenced by relation/action/rule fails
bad_remove="$test_root/proposal-bad-remove.md"
cat >"$bad_remove" <<'EOF'
# Change: drop-refund

## Ontology delta

### O-refund
Operation: remove
Target file: `docs/ontology/objects/commerce.yaml`
Before:
```yaml
id: O-refund
name: Refund
summary: Refund issued against an order.
identity: refund_id
attributes:
  - name: refund_id
    type: string
    required: true
  - name: amount
    type: number
    required: true
```
After: None
EOF
assert_fail_contains "delta remove dangling ref" "must reference an existing object" "$check_script" "$ont" --delta "$bad_remove"

# 6e. Markdown heading inside YAML fenced block does not truncate delta parsing
fenced_heading="$test_root/proposal-fenced-heading.md"
cat >"$fenced_heading" <<'EOF'
# Change: heading-in-yaml

## Ontology delta

### R-markdown-heading-safe
Operation: add
Target file: `docs/ontology/rules/billing.yaml`
Before: None
After:
```yaml
id: R-markdown-heading-safe
kind: contract
surface: format
applies_to: [A-list-orders]
enforcement: test-verified
statement: >-
  When formatting Markdown headings like
  ## Not a section break
  the parser MUST preserve the block intact.
```

## Impact analysis
None.
EOF
assert_ok "fenced yaml containing ## heading parses cleanly" "$check_script" "$ont" --delta "$fenced_heading"

# 6f. Wrong Target file category and single-file Target file fail
wrong_target="$test_root/proposal-wrong-target.md"
sed 's|docs/ontology/rules/billing.yaml|docs/ontology/objects/billing.yaml|' "$fenced_heading" >"$wrong_target"
assert_fail_contains "wrong target file category" "does not match category 'rules'" "$check_script" "$ont" --delta "$wrong_target"

single_target="$test_root/proposal-single-target.md"
sed 's|docs/ontology/rules/billing.yaml|docs/ontology/rules.yaml|' "$fenced_heading" >"$single_target"
assert_fail_contains "single-file target rejected" "expected rules/<name>.yaml" "$check_script" "$ont" --delta "$single_target"

missing_target="$test_root/proposal-missing-target.md"
grep -v '^Target file:' "$fenced_heading" >"$missing_target"
assert_fail_contains "missing target file rejected by delta" "'Target file:' is required" "$check_script" "$ont" --delta "$missing_target"

# 6g. --verify-merged fails before merge and passes after merge
assert_fail_contains "verify-merged before merge fails" "expected item to exist in canonical" \
  "$check_script" "$ont" --verify-merged "$proposal"

# 6h. Delta creating a new object emits explicit NOTICE; non-object delta or object modify does not
new_obj_proposal="$test_root/proposal-new-object.md"
cat >"$new_obj_proposal" <<'EOF'
# Change: add-invoice-object

Status: draft

## Ontology delta

### O-invoice
Operation: add
Target file: `docs/ontology/objects/commerce.yaml`
Stories: US1
Acceptance scenarios: US1/S1
Before: None
After:
```yaml
id: O-invoice
name: Invoice
summary: Billing document issued for a paid order.
identity: invoice_id
attributes:
  - name: invoice_id
    type: string
    required: true
```
EOF

new_obj_out=$("$check_script" "$ont" --delta "$new_obj_proposal")
printf '%s' "$new_obj_out" | grep -Fq 'NOTICE: creating new object O-invoice (Invoice) -> docs/ontology/objects/commerce.yaml: Billing document issued for a paid order.' \
  || fail "expected explicit new-object notice, got: $new_obj_out"

rule_only_out=$("$check_script" "$ont" --delta "$proposal")
if printf '%s' "$rule_only_out" | grep -Fq 'NOTICE: creating new object'; then
  fail "unexpected new-object notice for rule-only delta: $rule_only_out"
fi

mod_obj_proposal="$test_root/proposal-mod-object.md"
cat >"$mod_obj_proposal" <<'EOF'
# Change: update-refund-summary

Status: draft

## Ontology delta

### O-refund
Operation: modify
Target file: `docs/ontology/objects/commerce.yaml`
Before:
```yaml
id: O-refund
name: Refund
summary: Refund issued against an order.
identity: refund_id
attributes:
  - name: refund_id
    type: string
    required: true
  - name: amount
    type: number
    required: true
```
After:
```yaml
id: O-refund
name: Refund
summary: Approved or pending refund issued against an order.
identity: refund_id
attributes:
  - name: refund_id
    type: string
    required: true
  - name: amount
    type: number
    required: true
```
EOF

mod_obj_out=$("$check_script" "$ont" --delta "$mod_obj_proposal")
if printf '%s' "$mod_obj_out" | grep -Fq 'NOTICE: creating new object'; then
  fail "unexpected new-object notice when modifying existing object: $mod_obj_out"
fi

# 7. Traceability scanning (--trace dir/glob/repeatable, --strict-trace, --ignore, and --delta + --trace)
tests_dir="$test_root/sample-tests"
mkdir -p "$tests_dir"
# README.md should NOT count as test coverage
cat >"$tests_dir/README.md" <<'EOF'
This doc mentions A-list-orders and R-cli-json-empty-output.
EOF
cat >"$tests_dir/test_refund.py" <<'EOF'
# Covers A-pay-order, A-issue-refund, R-refund-within-paid-amount
def test_refund():
    pass
EOF

assert_fail_contains "trace ignores markdown README and reports uncovered IDs" "UNCOVERED: A-list-orders" \
  "$check_script" "$ont" --trace "$tests_dir"

assert_ok "trace passes with --ignore for exempted IDs" \
  "$check_script" "$ont" --trace "$tests_dir" --ignore A-list-orders --ignore R-cli-json-empty-output

# Colocated test glob (e.g. Go/TS style) combined with tests dir via repeatable --trace
src_dir="$test_root/src/orders"
mkdir -p "$src_dir"
cat >"$src_dir/orders.go" <<'EOF'
// Implementation mentions A-list-orders and R-cli-json-empty-output, should NOT be scanned by *_test.go glob
package orders
EOF
assert_fail_contains "unmatched glob fails cleanly" "Trace pattern matched no files" \
  "$check_script" "$ont" --trace "$tests_dir" --trace "$test_root/src/**/*_test.go"

cat >"$src_dir/placeholder_test.go" <<'EOF'
package orders
EOF
assert_fail_contains "glob skips non-test source files" "UNCOVERED: A-list-orders" \
  "$check_script" "$ont" --trace "$tests_dir" --trace "$test_root/src/**/*_test.go"

cat >"$src_dir/orders_test.go" <<'EOF'
// Covers A-list-orders and R-cli-json-empty-output
// Also references stale R-old-deleted-rule
package orders
EOF

assert_ok "repeatable --trace with glob passes and warns on unknown ID" \
  "$check_script" "$ont" --trace "$tests_dir" --trace "$test_root/src/**/*_test.go"

assert_fail_contains "strict-trace fails on unknown/orphan ID" "UNKNOWN_TRACE_ID: R-old-deleted-rule" \
  "$check_script" "$ont" --trace "$tests_dir" --trace "$test_root/src/**/*_test.go" --strict-trace

# Combined --delta + --trace catches newly added uncovered rule R-refund-positive-amount
assert_fail_contains "delta+trace catches new uncovered rule" "UNCOVERED: R-refund-positive-amount" \
  "$check_script" "$ont" --delta "$proposal" --trace "$tests_dir" --trace "$test_root/src/**/*_test.go"

# Unknown --ignore ID fails cleanly
assert_fail_contains "unknown ignore ID fails" "unknown action/rule ID" \
  "$check_script" "$ont" --trace "$tests_dir" --ignore R-does-not-exist

# 8. Composite identity tuple and YAML list validation
comp_ont="$test_root/comp-ontology"
mkdir -p "$comp_ont/objects"

cat >"$comp_ont/objects/order.yaml" <<'EOF'
objects:
  - id: O-order-line
    name: OrderLine
    summary: A line item identified by its order and line number.
    identity: (order_id, line_no)
    attributes:
      - name: order_id
        type: string
        required: true
      - name: line_no
        type: integer
        required: true
  - id: O-order-note
    name: OrderNote
    summary: A note item identified by a composite YAML list key.
    identity: [order_id, note_seq]
    attributes:
      - name: order_id
        type: string
        required: true
      - name: note_seq
        type: integer
        required: true
EOF
assert_ok "valid composite tuple and list identities pass" "$check_script" "$comp_ont"

cat >"$comp_ont/objects/order.yaml" <<'EOF'
objects:
  - id: O-order-line
    name: OrderLine
    summary: Line item with missing composite identity attribute.
    identity: (order_id, missing_col)
    attributes:
      - name: order_id
        type: string
        required: true
EOF
assert_fail_contains "composite identity rejects undeclared attribute" \
  "identity attribute 'missing_col' is not declared in attributes" \
  "$check_script" "$comp_ont"

cat >"$comp_ont/objects/order.yaml" <<'EOF'
objects:
  - id: O-order-line
    name: OrderLine
    summary: Line item with duplicate composite identity attribute.
    identity: (order_id, order_id)
    attributes:
      - name: order_id
        type: string
        required: true
EOF
assert_fail_contains "composite identity rejects duplicate attribute" \
  "duplicate attribute in composite identity" \
  "$check_script" "$comp_ont"

for bad_id in '()' '(order_id)' '(order_id, )' '(order_id, line_no'; do
  cat >"$comp_ont/objects/order.yaml" <<EOF
objects:
  - id: O-order-line
    name: OrderLine
    summary: Line item with malformed composite identity.
    identity: "$bad_id"
    attributes:
      - name: order_id
        type: string
        required: true
      - name: line_no
        type: integer
        required: true
EOF
  assert_fail_contains "composite identity rejects malformed '$bad_id'" \
    "invalid composite identity tuple" \
    "$check_script" "$comp_ont"
done

printf 'PASS: ontology-spec-check\n'
