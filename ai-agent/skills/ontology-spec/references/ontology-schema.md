# Ontology Schema Reference

Canonical ontology files live under `docs/ontology/` and are organized strictly by category subdirectories (`objects/*.yaml`, `relations/*.yaml`, `actions/*.yaml`, `rules/*.yaml`). Single-file layouts (`objects.yaml`, `relations.yaml`, `actions.yaml`, `rules.yaml`) are not supported. Create only the files the project actually needs.

## Global ID rules

- Every ID is globally unique across all files in `docs/ontology/`.
- Use meaningful lowercase kebab-case slugs after the prefix. Never use numeric IDs such as `O1` or `R1`.
- Keep existing IDs unless an approved change explicitly modifies or removes them.
- Prefixes:
  - Objects: `O-<kebab-slug>` (regex: `^O-[a-z0-9]+(?:-[a-z0-9]+)*$`)
  - Relations: `REL-<kebab-slug>` (regex: `^REL-[a-z0-9]+(?:-[a-z0-9]+)*$`)
  - Actions: `A-<kebab-slug>` (regex: `^A-[a-z0-9]+(?:-[a-z0-9]+)*$`)
  - Rules: `R-<kebab-slug>` (regex: `^R-[a-z0-9]+(?:-[a-z0-9]+)*$`)

## Modeling guardrails

- Strict schema: only documented fields are allowed on objects, relations, actions, rules, and their nested blocks; unknown or misspelled fields fail `ontology-spec-check`.
- **Model both domain and interaction concepts**: Every `REL-*`, `A-*`, and `R-*` ultimately anchors to an `O-*` object, so a brand-new project must define at least one core `O-*` before adding actions or rules. For interactive features—especially pages or views with multiple related/coordinated parts (e.g., linked panels, filter/list/detail regions, workspace/editor views, shared selections, drafts, or multi-step flows)—designing ontology elements (`O-*`, `REL-*`, `A-*`, `R-*`) to capture those interaction parts, their cross-region relationships, states, user actions, and synchronization rules is recommended. Once objects exist, do not invent extra fake objects for stateless styling atoms, CLI flags, or wire formats; model pure delivery and interface contracts as `kind: contract` rules with `surface`, attached via `applies_to` to existing `O-*`, `REL-*`, or `A-*` elements.
- Whenever creating a new `O-*` object, you MUST explicitly notify the user (ID, `name`, `summary`, target file, and why an existing object (with `contract` rules if applicable) does not suffice); never introduce a new `O-*` silently.
- Do not put implementation details, database schemas, architecture, task lists, or terminal transcripts into ontology items.
- Keep `Rule.applies_to` as the single source of truth linking rules to objects, relations, and actions; never duplicate rule lists inside `Action` definitions.
- Write every rule `statement` as a single observable sentence with exactly one `MUST`. Include any condition that changes the result in the same sentence so the rule stays testable without its change record; split distinct observable outcomes into separate rules.

## 1. Objects (`objects/*.yaml`)

> **Explicit notice required**: Creating any new `O-*` expands the ontology model. You MUST explicitly call out every new `O-*` (ID, `name`, `summary`, target file, and justification) to the user before requesting approval and again when reporting the merge into `docs/ontology/`.

Top-level key: `objects` (list of object items).

Required fields:
- `id`: `O-<kebab-slug>`
- `name`: human-readable name (non-empty string)
- `summary`: one-sentence domain or interaction definition (non-empty string)
- `identity`: primary identifier attribute name (non-empty string, e.g. `order_id`), or a composite primary key written as a tuple string (e.g. `(chnot_path, line)`) or YAML list (e.g. `[chnot_path, line]`) of 2+ distinct attribute names; every referenced attribute must exist in `attributes`
- `attributes`: non-empty list of `{ name, type, required, values?, constraints?, summary? }`
  - Allowed `type`: `string | number | integer | boolean | datetime | enum | object | list`
  - When `type: enum`, `values` MUST be a non-empty list of strings.

Optional fields:
- `states`: lifecycle state machine
  - `field`: name of an `enum` attribute declared in `attributes`
  - `initial`: state value present in that attribute's `values`
  - `transitions`: non-empty list of unique `{ from, to, via }`
    - `from` and `to` MUST be present in the state attribute's `values`.
    - `via` MUST reference an existing write action (`A-*` with `mutates: write`) whose `target` or `related_objects` includes this `O-*`.
    - Every value declared in `field`'s `values` MUST be reachable from `initial` via `transitions`.

```yaml
objects:
  - id: O-order
    name: Order
    summary: A confirmed customer purchase that can be paid and partially or fully refunded.
    identity: order_id
    attributes:
      - name: order_id
        type: string
        required: true
      - name: paid_amount
        type: number
        required: true
        constraints: ">= 0"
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
```

## 2. Relations (`relations/*.yaml`)

Top-level key: `relations` (list of relation items).

Required fields:
- `id`: `REL-<kebab-slug>`
- `from`: existing `O-*`
- `to`: existing `O-*`
- `cardinality`: `1:1 | 1:n | n:1 | n:m`
- `meaning`: one-sentence business semantics (non-empty string)

Optional fields:
- `lifecycle`: `composite | reference` (default: `reference`)
- `inverse`: reverse relationship label (string)

```yaml
relations:
  - id: REL-order-has-refund
    from: O-order
    to: O-refund
    cardinality: 1:n
    lifecycle: composite
    meaning: An order records zero or more refund requests issued against its paid amount.
```

## 3. Actions (`actions/*.yaml`)

Top-level key: `actions` (list of action items).

Actions represent public domain or user-interaction operations and executable entry points (use cases, UI interactions, API endpoints, CLI commands, Agent tools), not internal helper functions. Do NOT add a `rules` list to actions; rules link to actions via `Rule.applies_to`.

Required fields:
- `id`: `A-<kebab-slug>`
- `summary`: one-sentence action semantics (non-empty string)
- `mutates`: `read | write`
- `target`: existing `O-*`

Conditionally required fields:
- When `mutates: write`:
  - `actors`: non-empty list of role/principal names (required)
  - `confirmation`: `none | user | approval` (required)
  - `idempotency`: mapping `{ key, on_repeat }` or string `non-idempotent` (required)
    - When mapping: `key` (non-empty string) and `on_repeat` (`return-existing | reject | no-op`)
- When `mutates: read`:
  - `actors`, `confirmation`, `idempotency` are optional.

Optional fields:
- `related_objects`: list of existing `O-*`
- `inputs`: list of `{ name, type, required, values?, summary? }` (same allowed `type` enum and `enum` `values` requirement as Object attributes)
- `preconditions`: list of non-empty strings
- `effects`: list of non-empty strings
- `failure_modes`: list of `{ condition, outcome }`

```yaml
actions:
  - id: A-issue-refund
    summary: Issue a full or partial refund against a paid order.
    actors: [billing-operator, refund-agent]
    target: O-order
    related_objects: [O-refund]
    mutates: write
    confirmation: user
    idempotency:
      key: request_id
      on_repeat: return-existing
    inputs:
      - name: order_id
        type: string
        required: true
      - name: request_id
        type: string
        required: true
      - name: amount
        type: number
        required: true
    preconditions:
      - O-order.status == paid
    effects:
      - Create O-refund linked via REL-order-has-refund.
      - When cumulative approved refund equals O-order.paid_amount, transition O-order.status to refunded.
    failure_modes:
      - condition: Payment gateway is unavailable
        outcome: Reject the request without creating an approved O-refund or changing O-order.status.
```

## 4. Rules (`rules/*.yaml`)

Top-level key: `rules` (list of rule items).

Rules capture ALL testable observable constraints: both domain rules and non-domain delivery/interface contracts (`kind: contract`).

Required fields:
- `id`: `R-<kebab-slug>`
- `kind`: `invariant | precondition | authorization | policy | derivation | contract`
- `enforcement`: `runtime-gate | test-verified | both`
- `applies_to`: non-empty list of existing `O-*`, `REL-*`, or `A-*` IDs.
- `statement`: single observable normative sentence containing **exact word `MUST` once and only once**.

Conditionally required fields:
- When `kind` is a domain kind (`invariant | precondition | authorization | policy | derivation`):
  - `surface` MUST NOT be set.
- When `kind: contract`:
  - `surface`: `ui | cli | api | ops | format | other` (required).

Optional fields:
- `check`: structured machine-readable check hint (`{ when?, condition, outcome }`; `condition` and `outcome` are required non-empty strings, `when` is optional non-empty string).

```yaml
rules:
  - id: R-refund-within-paid-amount
    kind: invariant
    applies_to: [O-order, O-refund, REL-order-has-refund, A-issue-refund]
    enforcement: both
    statement: >-
      When A-issue-refund is requested, the system MUST reject the request if
      the sum of existing approved O-refund amounts for the O-order plus
      input.amount exceeds O-order.paid_amount.
    check:
      when: A-issue-refund
      condition: sum(O-order.REL-order-has-refund.approved.amount) + input.amount > O-order.paid_amount
      outcome: reject

  - id: R-cli-json-empty-output
    kind: contract
    surface: cli
    applies_to: [A-list-orders]
    enforcement: test-verified
    statement: >-
      When A-list-orders runs with --json and matches zero records, the system
      MUST print [] to stdout and exit with code 0.
```
