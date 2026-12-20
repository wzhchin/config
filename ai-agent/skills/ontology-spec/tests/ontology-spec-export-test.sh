#!/usr/bin/env bash

set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
export_script="$script_dir/../scripts/ontology-spec-export"
test_root=$(mktemp -d)
trap 'rm -rf -- "$test_root"' EXIT

fail() {
  printf 'FAIL: %s\n' "$1" >&2
  exit 1
}

assert_contains() {
  local text=$1
  local needle=$2
  printf '%s' "$text" | grep -Fq -- "$needle" || fail "output missing '$needle'"
}

ont="$test_root/docs/ontology"
mkdir -p "$ont"

cat >"$ont/objects.yaml" <<'EOF'
objects:
  - id: O-device
    name: Device
    summary: Physical equipment monitored for maintenance.
    identity: device_id
    attributes:
      - name: device_id
        type: string
        required: true
      - name: status
        type: enum
        required: true
        values: [online, maintenance, retired]
    states:
      field: status
      initial: online
      transitions:
        - from: online
          to: maintenance
          via: A-create-work-order
  - id: O-work-order
    name: WorkOrder
    summary: Maintenance ticket for a device.
    identity: order_id
    attributes:
      - name: order_id
        type: string
        required: true
EOF

cat >"$ont/relations.yaml" <<'EOF'
relations:
  - id: REL-device-has-work-order
    from: O-device
    to: O-work-order
    cardinality: 1:n
    lifecycle: composite
    meaning: A device tracks zero or more work orders.
EOF

cat >"$ont/actions.yaml" <<'EOF'
actions:
  - id: A-create-work-order
    summary: Open a maintenance work order.
    actors: [ops-operator]
    target: O-device
    related_objects: [O-work-order]
    mutates: write
    confirmation: none
    idempotency:
      key: request_id
      on_repeat: return-existing
EOF

cat >"$ont/rules.yaml" <<'EOF'
rules:
  - id: R-retired-device-no-work-order
    kind: invariant
    applies_to: [O-device, A-create-work-order]
    enforcement: both
    statement: When O-device.status is retired, A-create-work-order MUST reject the request.
  - id: R-cli-empty-json
    kind: contract
    surface: cli
    enforcement: test-verified
    statement: When CLI runs with --json and finds no work orders, it MUST print [].
EOF

out=$("$export_script" --format mermaid "$ont")
assert_contains "$out" 'erDiagram'
assert_contains "$out" 'O_device ||--o{ O_work_order : "REL-device-has-work-order"'
assert_contains "$out" 'stateDiagram-v2'
assert_contains "$out" '[*] --> online'
assert_contains "$out" 'online --> maintenance : A-create-work-order'
assert_contains "$out" '| `A-create-work-order` | write | `O-device` | ops-operator | none | R-retired-device-no-work-order |'
assert_contains "$out" '| `R-cli-empty-json` | cli | - | test-verified |'

# Preview export with --delta
proposal="$test_root/proposal.md"
cat >"$proposal" <<'EOF'
# Change: add-close-action

## Ontology delta

### A-close-work-order
Operation: add
Before: None
After:
```yaml
id: A-close-work-order
summary: Close a work order.
actors: [engineer]
target: O-work-order
mutates: write
confirmation: user
idempotency: non-idempotent
```
EOF

delta_out=$("$export_script" --format mermaid --delta "$proposal" "$ont")
assert_contains "$delta_out" '| `A-close-work-order` | write | `O-work-order` | engineer | user | - |'

printf 'PASS: ontology-spec-export\n'
