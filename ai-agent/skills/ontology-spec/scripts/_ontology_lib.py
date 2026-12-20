"""Shared ontology loading, validation, delta application, impact, and tracing."""

from __future__ import annotations

import copy
import os
import re
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write(
        "ontology-spec: PyYAML is required (install with: python3 -m pip install pyyaml)\n"
    )
    sys.exit(2)

CATEGORIES = ("objects", "relations", "actions", "rules")

ID_PATTERNS = {
    "objects": re.compile(r"^O-[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "relations": re.compile(r"^REL-[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "actions": re.compile(r"^A-[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "rules": re.compile(r"^R-[a-z0-9]+(?:-[a-z0-9]+)*$"),
}

ALLOWED_ATTR_TYPES = {
    "string",
    "number",
    "integer",
    "boolean",
    "datetime",
    "enum",
    "object",
    "list",
}
ALLOWED_CARDINALITIES = {"1:1", "1:n", "n:1", "n:m"}
ALLOWED_LIFECYCLES = {"composite", "reference"}
ALLOWED_MUTATES = {"read", "write"}
ALLOWED_CONFIRMATIONS = {"none", "user", "approval"}
ALLOWED_ON_REPEAT = {"return-existing", "reject", "no-op"}
DOMAIN_RULE_KINDS = {"invariant", "precondition", "authorization", "policy", "derivation"}
ALLOWED_RULE_KINDS = DOMAIN_RULE_KINDS | {"contract"}
ALLOWED_ENFORCEMENTS = {"runtime-gate", "test-verified", "both"}
ALLOWED_SURFACES = {"ui", "cli", "api", "ops", "format", "other"}

MUST_WORD_RE = re.compile(r"\bMUST\b")
TRACE_ID_RE = re.compile(r"\b(?:A|R)-[a-z0-9]+(?:-[a-z0-9]+)*\b")
SKIP_TRACE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}


def category_for_id(item_id: str) -> str | None:
    for category, pattern in ID_PATTERNS.items():
        if pattern.match(item_id):
            return category
    return None


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def load_ontology(ontology_dir: Path) -> tuple[dict[str, dict[str, dict[str, Any]]], list[str]]:
    """Load canonical ontology YAML files from ontology_dir.

    Returns (data_by_category, errors), where data_by_category[cat][id] = item_dict.
    """
    data: dict[str, dict[str, dict[str, Any]]] = {cat: {} for cat in CATEGORIES}
    errors: list[str] = []

    if not ontology_dir.exists():
        errors.append(f"Ontology directory does not exist: {ontology_dir}")
        return data, errors
    if not ontology_dir.is_dir():
        errors.append(f"Ontology path is not a directory: {ontology_dir}")
        return data, errors

    seen_ids: dict[str, str] = {}

    # Detect unexpected files or directories directly under docs/ontology/
    for entry in sorted(ontology_dir.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_file():
            if entry.suffix in (".yaml", ".yml"):
                if entry.stem not in CATEGORIES:
                    errors.append(
                        f"Unexpected ontology file '{entry.name}'; expected one of "
                        f"{', '.join(c + '.yaml' for c in CATEGORIES)}"
                    )
            else:
                errors.append(f"Unexpected non-YAML file in ontology directory: {entry.name}")
        elif entry.is_dir():
            if entry.name not in CATEGORIES:
                errors.append(
                    f"Unexpected ontology subdirectory '{entry.name}'; expected one of "
                    f"{', '.join(CATEGORIES)}"
                )

    for category in CATEGORIES:
        files: list[Path] = []
        single_yaml = ontology_dir / f"{category}.yaml"
        single_yml = ontology_dir / f"{category}.yml"
        subdir = ontology_dir / category

        if single_yaml.is_file():
            files.append(single_yaml)
        if single_yml.is_file():
            files.append(single_yml)
        if subdir.is_dir():
            for child in sorted(subdir.rglob("*")):
                if child.is_file():
                    if child.suffix in (".yaml", ".yml"):
                        files.append(child)
                    elif not child.name.startswith("."):
                        errors.append(f"Unexpected non-YAML file under {category}/: {child}")

        for path in files:
            try:
                raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            except yaml.YAMLError as exc:
                errors.append(f"{path}: invalid YAML: {exc}")
                continue
            except OSError as exc:
                errors.append(f"{path}: unable to read file: {exc}")
                continue

            if raw is None:
                continue
            if not isinstance(raw, dict):
                errors.append(f"{path}: top-level document must be a mapping with key '{category}'")
                continue
            extra_keys = set(raw.keys()) - {category}
            if extra_keys:
                errors.append(
                    f"{path}: unexpected top-level key(s) {sorted(extra_keys)}; only '{category}' is allowed"
                )
            items = raw.get(category)
            if items is None:
                continue
            if not isinstance(items, list):
                errors.append(f"{path}: '{category}' must be a list")
                continue

            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append(f"{path}: {category}[{idx}] must be a mapping")
                    continue
                item_id = item.get("id")
                if not _is_non_empty_str(item_id):
                    errors.append(f"{path}: {category}[{idx}] is missing a non-empty string 'id'")
                    continue
                if not ID_PATTERNS[category].match(item_id):
                    errors.append(
                        f"{path}: invalid {category[:-1]} id '{item_id}' "
                        f"(expected pattern {ID_PATTERNS[category].pattern})"
                    )
                    continue
                if item_id in seen_ids:
                    errors.append(
                        f"{path}: duplicate id '{item_id}' (already defined in {seen_ids[item_id]})"
                    )
                    continue
                seen_ids[item_id] = str(path)
                data[category][item_id] = item

    return data, errors


def _parse_fenced_yaml_or_none(
    lines: list[str], start_idx: int, label: str, entry_id: str
) -> tuple[Any, int, str | None]:
    """Parse `<Label>: None` or `<Label>:` followed by a ```yaml fenced block."""
    line = lines[start_idx].strip()
    rest = line[len(label) + 1 :].strip()
    if rest in ("None", "None."):
        return None, start_idx + 1, None
    if rest != "":
        return (
            None,
            start_idx + 1,
            f"Delta {entry_id}: '{label}:' must be 'None' or followed by a ```yaml block (got '{rest}')",
        )

    i = start_idx + 1
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    if i >= len(lines) or not lines[i].strip().startswith("```yaml"):
        return None, i, f"Delta {entry_id}: '{label}:' expected a ```yaml fenced block"

    i += 1
    block_lines: list[str] = []
    while i < len(lines) and lines[i].strip() != "```":
        block_lines.append(lines[i])
        i += 1
    if i >= len(lines):
        return None, i, f"Delta {entry_id}: unterminated ```yaml block under '{label}:'"

    block_text = "\n".join(block_lines)
    try:
        parsed = yaml.safe_load(block_text)
    except yaml.YAMLError as exc:
        return None, i + 1, f"Delta {entry_id}: invalid YAML in '{label}:': {exc}"
    if not isinstance(parsed, dict):
        return None, i + 1, f"Delta {entry_id}: '{label}:' YAML block must parse to a mapping"
    return parsed, i + 1, None


def parse_proposal_delta(proposal_path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse `## Ontology delta` entries from a proposal.md file."""
    errors: list[str] = []
    if not proposal_path.is_file():
        return [], [f"Proposal file does not exist: {proposal_path}"]

    text = proposal_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    delta_start = None
    for idx, line in enumerate(lines):
        if line.strip() == "## Ontology delta":
            delta_start = idx + 1
            break
    if delta_start is None:
        return [], [f"{proposal_path}: missing '## Ontology delta' section"]

    delta_end = len(lines)
    for idx in range(delta_start, len(lines)):
        if lines[idx].startswith("## ") and lines[idx].strip() != "## Ontology delta":
            delta_end = idx
            break

    section = lines[delta_start:delta_end]
    non_empty = [ln.strip() for ln in section if ln.strip()]
    if not non_empty:
        return [], [f"{proposal_path}: '## Ontology delta' section is empty (use 'None' for pure refactors)"]
    if len(non_empty) == 1 and non_empty[0] in ("None", "None."):
        return [], []

    entries: list[dict[str, Any]] = []
    i = 0
    while i < len(section):
        stripped = section[i].strip()
        if not stripped:
            i += 1
            continue
        if not stripped.startswith("### "):
            errors.append(
                f"{proposal_path}: unexpected line inside '## Ontology delta' before entry heading: '{stripped}'"
            )
            i += 1
            continue

        entry_id = stripped[4:].strip()
        category = category_for_id(entry_id)
        if category is None:
            errors.append(
                f"{proposal_path}: invalid delta heading ID '{entry_id}' "
                "(expected O-*, REL-*, A-*, or R-*)"
            )

        i += 1
        entry_end = i
        while entry_end < len(section) and not section[entry_end].strip().startswith("### "):
            entry_end += 1

        entry_lines = section[i:entry_end]
        operation: str | None = None
        before_set = False
        after_set = False
        before_val: Any = None
        after_val: Any = None

        j = 0
        while j < len(entry_lines):
            cur = entry_lines[j].strip()
            if not cur:
                j += 1
                continue
            if cur.startswith("Operation:"):
                operation = cur[len("Operation:") :].strip()
                j += 1
            elif cur.startswith("Before:"):
                before_set = True
                before_val, j, err = _parse_fenced_yaml_or_none(entry_lines, j, "Before", entry_id)
                if err:
                    errors.append(f"{proposal_path}: {err}")
            elif cur.startswith("After:"):
                after_set = True
                after_val, j, err = _parse_fenced_yaml_or_none(entry_lines, j, "After", entry_id)
                if err:
                    errors.append(f"{proposal_path}: {err}")
            else:
                j += 1

        if operation not in ("add", "modify", "remove"):
            errors.append(
                f"{proposal_path}: Delta {entry_id}: 'Operation:' must be add, modify, or remove (got {operation!r})"
            )
        if not before_set:
            errors.append(f"{proposal_path}: Delta {entry_id}: missing 'Before:'")
        if not after_set:
            errors.append(f"{proposal_path}: Delta {entry_id}: missing 'After:'")

        entries.append(
            {
                "id": entry_id,
                "category": category,
                "operation": operation,
                "before": before_val,
                "after": after_val,
            }
        )
        i = entry_end

    return entries, errors


def apply_delta(
    data: dict[str, dict[str, dict[str, Any]]],
    entries: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, dict[str, Any]]], list[str]]:
    """Apply parsed delta entries in memory onto a copy of ontology data."""
    merged = copy.deepcopy(data)
    errors: list[str] = []
    seen_delta_ids: set[str] = set()

    for entry in entries:
        entry_id = entry["id"]
        category = entry["category"]
        op = entry["operation"]
        before = entry["before"]
        after = entry["after"]

        if category is None or op not in ("add", "modify", "remove"):
            continue
        if entry_id in seen_delta_ids:
            errors.append(f"Delta {entry_id}: duplicate delta entry for the same ID")
            continue
        seen_delta_ids.add(entry_id)

        bucket = merged[category]

        if op == "add":
            if entry_id in bucket:
                errors.append(f"Delta {entry_id}: cannot add; ID already exists in docs/ontology/")
                continue
            if before is not None:
                errors.append(f"Delta {entry_id}: 'add' operation must have 'Before: None'")
                continue
            if not isinstance(after, dict):
                errors.append(f"Delta {entry_id}: 'add' operation requires a YAML mapping under 'After:'")
                continue
            if after.get("id") != entry_id:
                errors.append(
                    f"Delta {entry_id}: 'After' YAML id ({after.get('id')!r}) does not match heading '{entry_id}'"
                )
                continue
            bucket[entry_id] = after

        elif op == "modify":
            if entry_id not in bucket:
                errors.append(f"Delta {entry_id}: cannot modify; ID does not exist in docs/ontology/")
                continue
            if not isinstance(before, dict):
                errors.append(f"Delta {entry_id}: 'modify' operation requires a YAML mapping under 'Before:'")
                continue
            if bucket[entry_id] != before:
                errors.append(
                    f"Delta {entry_id}: 'Before' baseline does not match current canonical YAML in docs/ontology/"
                )
                continue
            if not isinstance(after, dict):
                errors.append(f"Delta {entry_id}: 'modify' operation requires a YAML mapping under 'After:'")
                continue
            if after.get("id") != entry_id:
                errors.append(
                    f"Delta {entry_id}: 'After' YAML id ({after.get('id')!r}) does not match heading '{entry_id}'"
                )
                continue
            bucket[entry_id] = after

        elif op == "remove":
            if entry_id not in bucket:
                errors.append(f"Delta {entry_id}: cannot remove; ID does not exist in docs/ontology/")
                continue
            if not isinstance(before, dict):
                errors.append(f"Delta {entry_id}: 'remove' operation requires a YAML mapping under 'Before:'")
                continue
            if bucket[entry_id] != before:
                errors.append(
                    f"Delta {entry_id}: 'Before' baseline does not match current canonical YAML in docs/ontology/"
                )
                continue
            if after is not None:
                errors.append(f"Delta {entry_id}: 'remove' operation must have 'After: None'")
                continue
            del bucket[entry_id]

    return merged, errors


def validate_ontology(data: dict[str, dict[str, dict[str, Any]]]) -> list[str]:
    """Validate schema, referential integrity, state machines, and anti-hollowing rules."""
    errors: list[str] = []

    objects = data["objects"]
    relations = data["relations"]
    actions = data["actions"]
    rules = data["rules"]

    # 1. Validate Objects
    for obj_id, obj in objects.items():
        if not _is_non_empty_str(obj.get("name")):
            errors.append(f"{obj_id}: missing non-empty string 'name'")
        if not _is_non_empty_str(obj.get("summary")):
            errors.append(f"{obj_id}: missing non-empty string 'summary'")
        identity = obj.get("identity")
        if not _is_non_empty_str(identity):
            errors.append(f"{obj_id}: missing non-empty string 'identity'")

        attrs = obj.get("attributes")
        attr_map: dict[str, dict[str, Any]] = {}
        if not isinstance(attrs, list) or not attrs:
            errors.append(f"{obj_id}: 'attributes' must be a non-empty list")
        else:
            for idx, attr in enumerate(attrs):
                if not isinstance(attr, dict):
                    errors.append(f"{obj_id}: attributes[{idx}] must be a mapping")
                    continue
                aname = attr.get("name")
                atype = attr.get("type")
                req = attr.get("required")
                if not _is_non_empty_str(aname):
                    errors.append(f"{obj_id}: attributes[{idx}] missing non-empty 'name'")
                    continue
                if aname in attr_map:
                    errors.append(f"{obj_id}: duplicate attribute '{aname}'")
                attr_map[aname] = attr
                if atype not in ALLOWED_ATTR_TYPES:
                    errors.append(
                        f"{obj_id}.{aname}: invalid type {atype!r} "
                        f"(allowed: {sorted(ALLOWED_ATTR_TYPES)})"
                    )
                if not isinstance(req, bool):
                    errors.append(f"{obj_id}.{aname}: 'required' must be a boolean")
                if atype == "enum":
                    vals = attr.get("values")
                    if not isinstance(vals, list) or not vals or not all(_is_non_empty_str(v) for v in vals):
                        errors.append(f"{obj_id}.{aname}: enum attribute must have a non-empty string list 'values'")

        if _is_non_empty_str(identity) and attr_map and identity not in attr_map:
            errors.append(f"{obj_id}: identity '{identity}' is not declared in attributes")

        states = obj.get("states")
        if states is not None:
            if not isinstance(states, dict):
                errors.append(f"{obj_id}: 'states' must be a mapping")
            else:
                field = states.get("field")
                initial = states.get("initial")
                transitions = states.get("transitions")
                state_values: set[str] = set()
                if not _is_non_empty_str(field):
                    errors.append(f"{obj_id}: states.field must be a non-empty string")
                elif field not in attr_map:
                    errors.append(f"{obj_id}: states.field '{field}' is not declared in attributes")
                else:
                    fattr = attr_map[field]
                    if fattr.get("type") != "enum" or not isinstance(fattr.get("values"), list):
                        errors.append(f"{obj_id}: states.field '{field}' must be an enum attribute with values")
                    else:
                        state_values = set(fattr["values"])

                if not _is_non_empty_str(initial):
                    errors.append(f"{obj_id}: states.initial must be a non-empty string")
                elif state_values and initial not in state_values:
                    errors.append(f"{obj_id}: states.initial '{initial}' is not in {field}.values")

                if not isinstance(transitions, list) or not transitions:
                    errors.append(f"{obj_id}: states.transitions must be a non-empty list")
                else:
                    for tidx, tr in enumerate(transitions):
                        if not isinstance(tr, dict):
                            errors.append(f"{obj_id}: states.transitions[{tidx}] must be a mapping")
                            continue
                        tr_from = tr.get("from")
                        tr_to = tr.get("to")
                        tr_via = tr.get("via")
                        if state_values:
                            if tr_from not in state_values:
                                errors.append(
                                    f"{obj_id}: states.transitions[{tidx}].from '{tr_from}' not in {field}.values"
                                )
                            if tr_to not in state_values:
                                errors.append(
                                    f"{obj_id}: states.transitions[{tidx}].to '{tr_to}' not in {field}.values"
                                )
                        if not _is_non_empty_str(tr_via) or tr_via not in actions:
                            errors.append(
                                f"{obj_id}: states.transitions[{tidx}].via '{tr_via}' references unknown action"
                            )
                        else:
                            act = actions[tr_via]
                            act_objs = set()
                            if _is_non_empty_str(act.get("target")):
                                act_objs.add(act["target"])
                            if isinstance(act.get("related_objects"), list):
                                act_objs.update(act["related_objects"])
                            if obj_id not in act_objs:
                                errors.append(
                                    f"{obj_id}: states.transitions[{tidx}].via '{tr_via}' does not target or relate to '{obj_id}'"
                                )

    # 2. Validate Relations
    for rel_id, rel in relations.items():
        rel_from = rel.get("from")
        rel_to = rel.get("to")
        card = rel.get("cardinality")
        meaning = rel.get("meaning")
        lifecycle = rel.get("lifecycle")

        if not _is_non_empty_str(rel_from) or rel_from not in objects:
            errors.append(f"{rel_id}: 'from' ({rel_from!r}) must reference an existing object")
        if not _is_non_empty_str(rel_to) or rel_to not in objects:
            errors.append(f"{rel_id}: 'to' ({rel_to!r}) must reference an existing object")
        if card not in ALLOWED_CARDINALITIES:
            errors.append(
                f"{rel_id}: invalid cardinality {card!r} (allowed: {sorted(ALLOWED_CARDINALITIES)})"
            )
        if not _is_non_empty_str(meaning):
            errors.append(f"{rel_id}: missing non-empty string 'meaning'")
        if lifecycle is not None and lifecycle not in ALLOWED_LIFECYCLES:
            errors.append(
                f"{rel_id}: invalid lifecycle {lifecycle!r} (allowed: {sorted(ALLOWED_LIFECYCLES)})"
            )

    # 3. Validate Actions
    for act_id, act in actions.items():
        if "rules" in act:
            errors.append(
                f"{act_id}: 'rules' field is not allowed on actions; link rules unidirectionally via Rule.applies_to"
            )
        if not _is_non_empty_str(act.get("summary")):
            errors.append(f"{act_id}: missing non-empty string 'summary'")
        mutates = act.get("mutates")
        if mutates not in ALLOWED_MUTATES:
            errors.append(f"{act_id}: 'mutates' must be 'read' or 'write' (got {mutates!r})")

        target = act.get("target")
        if target is not None:
            if not _is_non_empty_str(target) or target not in objects:
                errors.append(f"{act_id}: 'target' ({target!r}) must reference an existing object")
        elif mutates == "write":
            errors.append(f"{act_id}: write action must specify 'target'")

        related = act.get("related_objects")
        if related is not None:
            if not isinstance(related, list) or not all(_is_non_empty_str(o) for o in related):
                errors.append(f"{act_id}: 'related_objects' must be a list of object IDs")
            else:
                for oid in related:
                    if oid not in objects:
                        errors.append(f"{act_id}: related_objects references unknown object '{oid}'")

        actors = act.get("actors")
        if mutates == "write":
            if not isinstance(actors, list) or not actors or not all(_is_non_empty_str(a) for a in actors):
                errors.append(f"{act_id}: write action must specify a non-empty list 'actors'")
        elif actors is not None:
            if not isinstance(actors, list) or not all(_is_non_empty_str(a) for a in actors):
                errors.append(f"{act_id}: 'actors' must be a list of non-empty strings")

        confirmation = act.get("confirmation")
        if mutates == "write":
            if confirmation not in ALLOWED_CONFIRMATIONS:
                errors.append(
                    f"{act_id}: write action must specify 'confirmation' in {sorted(ALLOWED_CONFIRMATIONS)}"
                )
        elif confirmation is not None and confirmation not in ALLOWED_CONFIRMATIONS:
            errors.append(
                f"{act_id}: invalid confirmation {confirmation!r} (allowed: {sorted(ALLOWED_CONFIRMATIONS)})"
            )

        idem = act.get("idempotency")
        if mutates == "write":
            if idem is None:
                errors.append(f"{act_id}: write action must specify 'idempotency'")
            elif idem == "non-idempotent":
                pass
            elif isinstance(idem, dict):
                if not _is_non_empty_str(idem.get("key")):
                    errors.append(f"{act_id}: idempotency.key must be a non-empty string")
                if idem.get("on_repeat") not in ALLOWED_ON_REPEAT:
                    errors.append(
                        f"{act_id}: idempotency.on_repeat must be in {sorted(ALLOWED_ON_REPEAT)}"
                    )
            else:
                errors.append(
                    f"{act_id}: 'idempotency' must be 'non-idempotent' or a mapping {{key, on_repeat}}"
                )

        inputs = act.get("inputs")
        if inputs is not None:
            if not isinstance(inputs, list):
                errors.append(f"{act_id}: 'inputs' must be a list")
            else:
                for idx, inp in enumerate(inputs):
                    if not isinstance(inp, dict):
                        errors.append(f"{act_id}: inputs[{idx}] must be a mapping")
                        continue
                    if not _is_non_empty_str(inp.get("name")):
                        errors.append(f"{act_id}: inputs[{idx}] missing non-empty 'name'")
                    if inp.get("type") not in ALLOWED_ATTR_TYPES:
                        errors.append(f"{act_id}: inputs[{idx}] invalid type {inp.get('type')!r}")
                    if not isinstance(inp.get("required"), bool):
                        errors.append(f"{act_id}: inputs[{idx}] 'required' must be a boolean")

        failure_modes = act.get("failure_modes")
        if failure_modes is not None:
            if not isinstance(failure_modes, list):
                errors.append(f"{act_id}: 'failure_modes' must be a list")
            else:
                for idx, fm in enumerate(failure_modes):
                    if not isinstance(fm, dict) or not _is_non_empty_str(fm.get("condition")) or not _is_non_empty_str(fm.get("outcome")):
                        errors.append(
                            f"{act_id}: failure_modes[{idx}] must have non-empty 'condition' and 'outcome'"
                        )

    # 4. Validate Rules
    valid_targets = set(objects.keys()) | set(relations.keys()) | set(actions.keys())
    for rule_id, rule in rules.items():
        kind = rule.get("kind")
        if kind not in ALLOWED_RULE_KINDS:
            errors.append(f"{rule_id}: invalid kind {kind!r} (allowed: {sorted(ALLOWED_RULE_KINDS)})")

        enforcement = rule.get("enforcement")
        if enforcement not in ALLOWED_ENFORCEMENTS:
            errors.append(
                f"{rule_id}: invalid enforcement {enforcement!r} (allowed: {sorted(ALLOWED_ENFORCEMENTS)})"
            )

        stmt = rule.get("statement")
        if not _is_non_empty_str(stmt):
            errors.append(f"{rule_id}: missing non-empty string 'statement'")
        else:
            must_count = len(MUST_WORD_RE.findall(stmt))
            if must_count != 1:
                errors.append(
                    f"{rule_id}: 'statement' must contain the exact word 'MUST' once (found {must_count})"
                )

        applies_to = rule.get("applies_to")
        if kind in DOMAIN_RULE_KINDS:
            if not isinstance(applies_to, list) or not applies_to:
                errors.append(f"{rule_id}: domain rule ({kind}) must declare a non-empty 'applies_to' list")
        elif kind == "contract":
            surface = rule.get("surface")
            if surface not in ALLOWED_SURFACES:
                errors.append(
                    f"{rule_id}: contract rule must specify 'surface' in {sorted(ALLOWED_SURFACES)}"
                )

        if applies_to is not None:
            if not isinstance(applies_to, list) or not all(_is_non_empty_str(t) for t in applies_to):
                errors.append(f"{rule_id}: 'applies_to' must be a list of ontology IDs")
            else:
                for tid in applies_to:
                    if tid not in valid_targets:
                        errors.append(
                            f"{rule_id}: applies_to references unknown ontology element '{tid}'"
                        )

    return errors


def compute_impact(
    data: dict[str, dict[str, dict[str, Any]]], target_ids: list[str]
) -> tuple[dict[str, set[str]], list[str]]:
    """Compute direct and transitive reverse dependents for target_ids."""
    all_ids = (
        set(data["objects"].keys())
        | set(data["relations"].keys())
        | set(data["actions"].keys())
        | set(data["rules"].keys())
    )
    errors = [f"Unknown ontology ID: {tid}" for tid in target_ids if tid not in all_ids]
    if errors:
        return {"direct": set(), "transitive": set()}, errors

    # Build reverse dependency map: referenced_id -> set of dependent_ids
    rev: dict[str, set[str]] = {eid: set() for eid in all_ids}

    for obj_id, obj in data["objects"].items():
        states = obj.get("states")
        if isinstance(states, dict):
            for tr in states.get("transitions") or []:
                via = tr.get("via")
                if via in rev:
                    rev[via].add(obj_id)

    for rel_id, rel in data["relations"].items():
        for key in ("from", "to"):
            ref = rel.get(key)
            if ref in rev:
                rev[ref].add(rel_id)

    for act_id, act in data["actions"].items():
        target = act.get("target")
        if target in rev:
            rev[target].add(act_id)
        for oid in act.get("related_objects") or []:
            if oid in rev:
                rev[oid].add(act_id)

    for rule_id, rule in data["rules"].items():
        for ref in rule.get("applies_to") or []:
            if ref in rev:
                rev[ref].add(rule_id)

    seeds = set(target_ids)
    direct: set[str] = set()
    for seed in seeds:
        direct.update(rev.get(seed, set()))
    direct -= seeds

    visited = seeds | direct
    frontier = set(direct)
    transitive: set[str] = set()
    while frontier:
        nxt: set[str] = set()
        for node in frontier:
            for dep in rev.get(node, set()):
                if dep not in visited:
                    visited.add(dep)
                    transitive.add(dep)
                    nxt.add(dep)
        frontier = nxt

    return {"direct": direct, "transitive": transitive}, []


def scan_trace(
    data: dict[str, dict[str, dict[str, Any]]],
    tests_dir: Path,
    ignore_ids: set[str],
) -> tuple[dict[str, Any], list[str]]:
    """Scan tests_dir for A-* and R-* IDs and report coverage."""
    if not tests_dir.exists() or not tests_dir.is_dir():
        return {}, [f"Tests directory does not exist: {tests_dir}"]

    required = set(data["actions"].keys()) | set(data["rules"].keys())
    unknown_ignores = sorted(ignore_ids - required)
    errors = [f"--ignore references unknown action/rule ID: {iid}" for iid in unknown_ignores]

    found_locations: dict[str, set[str]] = {}
    for root, dirs, files in os.walk(tests_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_TRACE_DIRS)
        for fname in sorted(files):
            fpath = Path(root) / fname
            try:
                content = fpath.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = str(fpath.relative_to(tests_dir))
            for match in TRACE_ID_RE.findall(content):
                if match in required:
                    found_locations.setdefault(match, set()).add(rel)

    covered = sorted(found_locations.keys())
    ignored = sorted(required & ignore_ids)
    uncovered = sorted(required - set(found_locations.keys()) - ignore_ids)

    return {
        "required_count": len(required),
        "covered": {k: sorted(found_locations[k]) for k in covered},
        "ignored": ignored,
        "uncovered": uncovered,
    }, errors
