#!/usr/bin/env bash

set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
apply_script="$script_dir/../scripts/ontology-spec-apply"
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

assert_contains() {
  local file=$1
  local needle=$2
  grep -Fq -- "$needle" "$file" || fail "$file missing expected text: $needle"
}

assert_not_contains() {
  local file=$1
  local needle=$2
  if grep -Fq -- "$needle" "$file"; then
    fail "$file should not contain: $needle"
  fi
}

ont="$test_root/project/docs/ontology"
mkdir -p "$ont/objects" "$ont/actions" "$ont/rules"

cat >"$ont/objects/orders.yaml" <<'EOF'
# Domain objects file header comment
objects:
  # Core order entity comment
  - id: O-order
    name: Order
    summary: Customer order.
    identity: order_id
    attributes:
      - name: order_id
        type: string
        required: true
EOF

cat >"$ont/actions/orders.yaml" <<'EOF'
# Domain actions header comment
actions:
  # Untouched read action comment
  - id: A-list-orders
    summary: List matching orders.
    target: O-order
    mutates: read
  # Temporary action to be removed
  - id: A-legacy-export
    summary: Legacy export endpoint.
    target: O-order
    mutates: read
EOF

cat >"$ont/rules/cli.yaml" <<'EOF'
# Rules file header comment
rules:
  - id: R-cli-json-empty-output
    kind: contract
    surface: cli
    applies_to: [A-list-orders]
    enforcement: test-verified
    statement: When A-list-orders runs with --json and matches nothing, the system MUST print [].
EOF

# 1. Dry-run does not modify disk
proposal="$test_root/proposal-apply.md"
cat >"$proposal" <<'EOF'
# Change: refine-cli-and-add-audit

Status: approved

## Ontology delta

### A-legacy-export
Operation: remove
Target file: `docs/ontology/actions/orders.yaml`
Stories: US1
Acceptance scenarios: US1/S1
Before:
```yaml
id: A-legacy-export
summary: Legacy export endpoint.
target: O-order
mutates: read
```
After: None

### R-cli-json-empty-output
Operation: modify
Target file: `docs/ontology/rules/cli.yaml`
Stories: US1
Acceptance scenarios: US1/S1
Before:
```yaml
id: R-cli-json-empty-output
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: When A-list-orders runs with --json and matches nothing, the system MUST print [].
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

### R-order-id-format
Operation: add
Target file: `docs/ontology/rules/validation.yaml`
Stories: US1
Acceptance scenarios: US1/S2
Before: None
After:
```yaml
id: R-order-id-format
kind: invariant
applies_to: [O-order]
enforcement: both
statement: Every O-order MUST have a non-empty order_id.
check:
  condition: len(O-order.order_id) == 0
  outcome: reject
```
EOF

actions_before=$(cat "$ont/actions/orders.yaml")
rules_before=$(cat "$ont/rules/cli.yaml")

dry_out=$("$apply_script" "$proposal" --ontology-dir "$ont" --dry-run)
printf '%s' "$dry_out" | grep -Fq 'DRY-RUN [update]' || fail "missing dry-run update output: $dry_out"
printf '%s' "$dry_out" | grep -Fq 'DRY-RUN [create]' || fail "missing dry-run create output: $dry_out"
[[ "$(cat "$ont/actions/orders.yaml")" == "$actions_before" ]] || fail "dry-run modified actions/orders.yaml"
[[ ! -e "$ont/rules/validation.yaml" ]] || fail "dry-run created rules/validation.yaml"

# 2. Failed apply leaves disk completely untouched (atomic validation before write)
bad_proposal="$test_root/proposal-bad.md"
cat >"$bad_proposal" <<'EOF'
# Change: partial-failure

## Ontology delta

### R-good-new-rule
Operation: add
Target file: `docs/ontology/rules/new.yaml`
Before: None
After:
```yaml
id: R-good-new-rule
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: CLI MUST exit 0 on --version.
```

### R-cli-json-empty-output
Operation: modify
Target file: `docs/ontology/rules/cli.yaml`
Before:
```yaml
id: R-cli-json-empty-output
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: WRONG BASELINE THAT MUST CAUSE ABORT.
```
After:
```yaml
id: R-cli-json-empty-output
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: CLI MUST print [].
```
EOF

assert_fail_contains "bad proposal aborts cleanly" "baseline does not match" \
  "$apply_script" "$bad_proposal" --ontology-dir "$ont"
[[ ! -e "$ont/rules/new.yaml" ]] || fail "failed apply created rules/new.yaml"
[[ "$(cat "$ont/rules/cli.yaml")" == "$rules_before" ]] || fail "failed apply modified rules/cli.yaml"

# 3. Missing Target file fails cleanly
missing_tf="$test_root/proposal-no-tf.md"
cat >"$missing_tf" <<'EOF'
# Change: no-target-file

## Ontology delta

### R-missing-tf
Operation: add
Before: None
After:
```yaml
id: R-missing-tf
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: CLI MUST exit 0.
```
EOF
assert_fail_contains "missing Target file rejected by apply" "'Target file:' is required" \
  "$apply_script" "$missing_tf" --ontology-dir "$ont"

# 3b. Single-file Target file rejected by apply
single_tf="$test_root/proposal-single-tf.md"
cat >"$single_tf" <<'EOF'
# Change: single-target-file

## Ontology delta

### R-single-tf
Operation: add
Target file: `docs/ontology/rules.yaml`
Before: None
After:
```yaml
id: R-single-tf
kind: contract
surface: cli
applies_to: [A-list-orders]
enforcement: test-verified
statement: CLI MUST exit 0.
```
EOF
assert_fail_contains "single-file Target file rejected by apply" "expected rules/<name>.yaml" \
  "$apply_script" "$single_tf" --ontology-dir "$ont"

# 4. Successful apply updates existing files preserving comments, creates subdir file, and passes --verify-merged
apply_out=$("$apply_script" "$proposal" --ontology-dir "$ont")
printf '%s' "$apply_out" | grep -Fq 'APPLIED [update]' || fail "missing APPLIED update output: $apply_out"
printf '%s' "$apply_out" | grep -Fq 'APPLIED [create]' || fail "missing APPLIED create output: $apply_out"

assert_contains "$ont/actions/orders.yaml" '# Domain actions header comment'
assert_contains "$ont/actions/orders.yaml" '# Untouched read action comment'
assert_contains "$ont/actions/orders.yaml" 'id: A-list-orders'
assert_not_contains "$ont/actions/orders.yaml" 'A-legacy-export'

assert_contains "$ont/rules/cli.yaml" '# Rules file header comment'
assert_contains "$ont/rules/cli.yaml" 'matches zero orders'

[[ -f "$ont/rules/validation.yaml" ]] || fail "expected rules/validation.yaml to be created"
assert_contains "$ont/rules/validation.yaml" 'id: R-order-id-format'

assert_ok "canonical check passes after apply" "$check_script" "$ont"
assert_ok "verify-merged passes after apply" "$check_script" "$ont" --verify-merged "$proposal"

# 5. Removing the last item in a file leaves valid `<category>: []` and preserves header comment
remove_last="$test_root/proposal-remove-last.md"
cat >"$remove_last" <<'EOF'
# Change: remove-validation-rule

## Ontology delta

### R-order-id-format
Operation: remove
Target file: `docs/ontology/rules/validation.yaml`
Before:
```yaml
id: R-order-id-format
kind: invariant
applies_to: [O-order]
enforcement: both
statement: Every O-order MUST have a non-empty order_id.
check:
  condition: len(O-order.order_id) == 0
  outcome: reject
```
After: None
EOF

assert_ok "remove last item in file" "$apply_script" "$remove_last" --ontology-dir "$ont"
assert_contains "$ont/rules/validation.yaml" 'rules: []'
assert_ok "canonical check passes with empty list file" "$check_script" "$ont"
assert_ok "verify-merged passes for removal" "$check_script" "$ont" --verify-merged "$remove_last"

# 6. Pure refactor (None) is a clean NOOP
noop_prop="$test_root/proposal-noop.md"
cat >"$noop_prop" <<'EOF'
# Change: pure-refactor

## Ontology delta

None.
EOF
noop_out=$("$apply_script" "$noop_prop" --ontology-dir "$ont")
printf '%s' "$noop_out" | grep -Fq 'NOOP:' || fail "expected NOOP output, got: $noop_out"

# 7. Adding a new object emits explicit NOTICE on both dry-run and apply
if printf '%s' "$apply_out" | grep -Fq 'NOTICE: creating new object'; then
  fail "unexpected new-object notice for non-object delta: $apply_out"
fi

new_obj_prop="$test_root/proposal-add-object.md"
cat >"$new_obj_prop" <<'EOF'
# Change: add-shipment-object

Status: approved

## Ontology delta

### O-shipment
Operation: add
Target file: `docs/ontology/objects/orders.yaml`
Stories: US1
Acceptance scenarios: US1/S1
Before: None
After:
```yaml
id: O-shipment
name: Shipment
summary: Physical delivery package for an order.
identity: shipment_id
attributes:
  - name: shipment_id
    type: string
    required: true
```
EOF

new_obj_dry=$("$apply_script" "$new_obj_prop" --ontology-dir "$ont" --dry-run)
printf '%s' "$new_obj_dry" | grep -Fq "NOTICE: creating new object O-shipment (Shipment) -> $ont/objects/orders.yaml: Physical delivery package for an order." \
  || fail "missing new-object notice on dry-run: $new_obj_dry"

new_obj_applied=$("$apply_script" "$new_obj_prop" --ontology-dir "$ont")
printf '%s' "$new_obj_applied" | grep -Fq "NOTICE: creating new object O-shipment (Shipment) -> $ont/objects/orders.yaml: Physical delivery package for an order." \
  || fail "missing new-object notice on apply: $new_obj_applied"
assert_ok "canonical check passes after adding new object" "$check_script" "$ont"
assert_ok "verify-merged passes after adding new object" "$check_script" "$ont" --verify-merged "$new_obj_prop"

printf 'PASS: ontology-spec-apply\n'
