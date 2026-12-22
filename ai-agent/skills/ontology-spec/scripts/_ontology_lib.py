"""Shared ontology loading, validation, delta application, impact, and tracing."""

from __future__ import annotations

import copy
import glob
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

# Allowed schema keys (strict unknown-field detection)
OBJECT_ALLOWED_KEYS = {"id", "name", "summary", "identity", "attributes", "states"}
ATTR_ALLOWED_KEYS = {"name", "type", "required", "values", "constraints", "summary"}
STATES_ALLOWED_KEYS = {"field", "initial", "transitions"}
TRANSITION_ALLOWED_KEYS = {"from", "to", "via"}
RELATION_ALLOWED_KEYS = {"id", "from", "to", "cardinality", "meaning", "lifecycle", "inverse"}
ACTION_ALLOWED_KEYS = {
    "id",
    "summary",
    "mutates",
    "target",
    "related_objects",
    "actors",
    "confirmation",
    "idempotency",
    "inputs",
    "preconditions",
    "effects",
    "failure_modes",
}
IDEMPOTENCY_ALLOWED_KEYS = {"key", "on_repeat"}
INPUT_ALLOWED_KEYS = {"name", "type", "required", "values", "summary"}
FAILURE_MODE_ALLOWED_KEYS = {"condition", "outcome"}
RULE_ALLOWED_KEYS = {"id", "kind", "enforcement", "statement", "applies_to", "surface", "check"}
RULE_CHECK_ALLOWED_KEYS = {"when", "condition", "outcome"}

MUST_WORD_RE = re.compile(r"\bMUST\b")
TRACE_ID_RE = re.compile(r"\b(?:A|R)-[a-z0-9]+(?:-[a-z0-9]+)*\b")
SKIP_TRACE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}
SKIP_TRACE_SUFFIXES = {
    ".md",
    ".markdown",
    ".txt",
    ".rst",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".lock",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".pdf",
    ".ico",
    ".wasm",
}


def category_for_id(item_id: str) -> str | None:
    for category, pattern in ID_PATTERNS.items():
        if pattern.match(item_id):
            return category
    return None


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _check_unknown_keys(
    mapping: dict[str, Any], allowed: set[str], context: str, errors: list[str]
) -> None:
    unknown = sorted(set(mapping.keys()) - allowed)
    if unknown:
        errors.append(
            f"{context}: unexpected field(s) {unknown} (allowed: {sorted(allowed)})"
        )


def load_ontology_with_sources(
    ontology_dir: Path,
) -> tuple[dict[str, dict[str, dict[str, Any]]], dict[str, Path], list[str]]:
    """Load canonical ontology YAML files and track each item's source path."""
    data: dict[str, dict[str, dict[str, Any]]] = {cat: {} for cat in CATEGORIES}
    sources: dict[str, Path] = {}
    errors: list[str] = []

    if not ontology_dir.exists():
        errors.append(f"Ontology directory does not exist: {ontology_dir}")
        return data, sources, errors
    if not ontology_dir.is_dir():
        errors.append(f"Ontology path is not a directory: {ontology_dir}")
        return data, sources, errors

    seen_ids: dict[str, str] = {}

    for entry in sorted(ontology_dir.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_file():
            if entry.suffix in (".yaml", ".yml") and entry.stem in CATEGORIES:
                errors.append(
                    f"Single-file ontology '{entry.name}' is not supported; store YAML files under "
                    f"{entry.stem}/ (e.g. {entry.stem}/<name>.yaml)"
                )
            else:
                errors.append(
                    f"Unexpected file in ontology directory: '{entry.name}'; store YAML files under "
                    f"{', '.join(c + '/' for c in CATEGORIES)}"
                )
        elif entry.is_dir():
            if entry.name not in CATEGORIES:
                errors.append(
                    f"Unexpected ontology subdirectory '{entry.name}'; expected one of "
                    f"{', '.join(CATEGORIES)}"
                )

    for category in CATEGORIES:
        files: list[Path] = []
        subdir = ontology_dir / category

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
                sources[item_id] = path
                data[category][item_id] = item

    return data, sources, errors


def load_ontology(ontology_dir: Path) -> tuple[dict[str, dict[str, dict[str, Any]]], list[str]]:
    """Load canonical ontology YAML files from ontology_dir.

    Returns (data_by_category, errors), where data_by_category[cat][id] = item_dict.
    """
    data, _, errors = load_ontology_with_sources(ontology_dir)
    return data, errors


def _fence_marker(stripped_line: str) -> tuple[str, int] | None:
    """Return (fence_char, fence_len) if stripped_line opens/closes a Markdown code fence."""
    if stripped_line.startswith("```"):
        ch = "`"
    elif stripped_line.startswith("~~~"):
        ch = "~"
    else:
        return None
    count = 0
    for c in stripped_line:
        if c == ch:
            count += 1
        else:
            break
    return (ch, count) if count >= 3 else None


def _parse_fenced_yaml_or_none(
    lines: list[str], start_idx: int, label: str, entry_id: str
) -> tuple[Any, str | None, int, str | None]:
    """Parse `<Label>: None` or `<Label>:` followed by a ```yaml fenced block.

    Returns (parsed_value, raw_yaml_text, next_idx, error).
    """
    line = lines[start_idx].strip()
    rest = line[len(label) + 1 :].strip()
    if rest in ("None", "None."):
        return None, None, start_idx + 1, None
    if rest != "":
        return (
            None,
            None,
            start_idx + 1,
            f"Delta {entry_id}: '{label}:' must be 'None' or followed by a ```yaml block (got '{rest}')",
        )

    i = start_idx + 1
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    if i >= len(lines):
        return None, None, i, f"Delta {entry_id}: '{label}:' expected a ```yaml fenced block"

    open_stripped = lines[i].strip()
    marker = _fence_marker(open_stripped)
    if marker is None:
        return None, None, i, f"Delta {entry_id}: '{label}:' expected a ```yaml fenced block"
    fence_char, fence_len = marker
    info = open_stripped[fence_len:].strip().lower()
    if info not in ("yaml", "yml"):
        return None, None, i, f"Delta {entry_id}: '{label}:' expected a ```yaml fenced block"

    i += 1
    block_lines: list[str] = []
    closed = False
    while i < len(lines):
        cur_stripped = lines[i].strip()
        close_marker = _fence_marker(cur_stripped)
        if (
            close_marker is not None
            and close_marker[0] == fence_char
            and close_marker[1] >= fence_len
            and cur_stripped[close_marker[1] :].strip() == ""
        ):
            closed = True
            break
        block_lines.append(lines[i])
        i += 1
    if not closed:
        return None, None, i, f"Delta {entry_id}: unterminated ```yaml block under '{label}:'"

    block_text = "\n".join(block_lines)
    try:
        parsed = yaml.safe_load(block_text)
    except yaml.YAMLError as exc:
        return None, None, i + 1, f"Delta {entry_id}: invalid YAML in '{label}:': {exc}"
    if not isinstance(parsed, dict):
        return None, None, i + 1, f"Delta {entry_id}: '{label}:' YAML block must parse to a mapping"
    return parsed, block_text, i + 1, None


def _strip_code_ticks(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == "`" and value[-1] == "`":
        return value[1:-1].strip()
    return value


def resolve_target_file(
    ontology_dir: Path, target_file: str, category: str
) -> tuple[Path | None, str | None]:
    """Resolve and validate a proposal entry's Target file against ontology_dir and category."""
    raw = _strip_code_ticks(target_file)
    if not raw:
        return None, "Target file cannot be empty"

    raw_path = Path(raw)
    if raw_path.is_absolute():
        return None, f"Target file '{raw}' must be a relative path"
    if ".." in raw_path.parts:
        return None, f"Target file '{raw}' must not contain '..'"

    parts = raw_path.parts
    rel_parts: tuple[str, ...]
    # Accept both `docs/ontology/<rel>` (or `<ontology_dir>/<rel>`) and `<rel>` directly.
    ont_parts = ontology_dir.parts
    if len(parts) > len(ont_parts) and parts[: len(ont_parts)] == ont_parts:
        rel_parts = parts[len(ont_parts) :]
    elif len(parts) >= 3 and parts[0] == "docs" and parts[1] == "ontology":
        rel_parts = parts[2:]
    else:
        rel_parts = parts

    if not rel_parts:
        return None, f"Target file '{raw}' does not specify a file under {ontology_dir}"

    rel_path = Path(*rel_parts)
    if rel_path.suffix not in (".yaml", ".yml"):
        return None, f"Target file '{raw}' must end with .yaml or .yml"

    valid_subdir = len(rel_parts) >= 2 and rel_parts[0] == category
    if not valid_subdir:
        return (
            None,
            f"Target file '{raw}' does not match category '{category}' "
            f"(expected {category}/<name>.yaml)",
        )

    resolved = (ontology_dir / rel_path).resolve()
    ont_resolved = ontology_dir.resolve()
    try:
        resolved.relative_to(ont_resolved)
    except ValueError:
        return None, f"Target file '{raw}' escapes ontology directory '{ontology_dir}'"

    return ontology_dir / rel_path, None


def parse_proposal_delta(proposal_path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse `## Ontology delta` entries from a proposal.md file (code-fence aware)."""
    errors: list[str] = []
    if not proposal_path.is_file():
        return [], [f"Proposal file does not exist: {proposal_path}"]

    text = proposal_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    delta_start = None
    in_fence: tuple[str, int] | None = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        marker = _fence_marker(stripped)
        if in_fence is None:
            if marker is not None:
                in_fence = marker
                continue
            if stripped == "## Ontology delta":
                delta_start = idx + 1
                break
        else:
            if (
                marker is not None
                and marker[0] == in_fence[0]
                and marker[1] >= in_fence[1]
                and stripped[marker[1] :].strip() == ""
            ):
                in_fence = None

    if delta_start is None:
        return [], [f"{proposal_path}: missing '## Ontology delta' section"]

    delta_end = len(lines)
    in_fence = None
    for idx in range(delta_start, len(lines)):
        stripped = lines[idx].strip()
        marker = _fence_marker(stripped)
        if in_fence is None:
            if marker is not None:
                in_fence = marker
                continue
            if lines[idx].startswith("## ") and stripped != "## Ontology delta":
                delta_end = idx
                break
        else:
            if (
                marker is not None
                and marker[0] == in_fence[0]
                and marker[1] >= in_fence[1]
                and stripped[marker[1] :].strip() == ""
            ):
                in_fence = None

    section = lines[delta_start:delta_end]
    non_empty = [ln.strip() for ln in section if ln.strip()]
    if not non_empty:
        return [], [
            f"{proposal_path}: '## Ontology delta' section is empty (use 'None' for pure refactors)"
        ]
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
        entry_fence: tuple[str, int] | None = None
        while entry_end < len(section):
            s = section[entry_end].strip()
            m = _fence_marker(s)
            if entry_fence is None:
                if m is not None:
                    entry_fence = m
                elif s.startswith("### "):
                    break
            else:
                if (
                    m is not None
                    and m[0] == entry_fence[0]
                    and m[1] >= entry_fence[1]
                    and s[m[1] :].strip() == ""
                ):
                    entry_fence = None
            entry_end += 1

        entry_lines = section[i:entry_end]
        operation: str | None = None
        target_file: str | None = None
        before_set = False
        after_set = False
        before_val: Any = None
        after_val: Any = None
        after_raw: str | None = None

        j = 0
        while j < len(entry_lines):
            cur = entry_lines[j].strip()
            if not cur:
                j += 1
                continue
            if cur.startswith("Operation:"):
                operation = cur[len("Operation:") :].strip()
                j += 1
            elif cur.startswith("Target file:"):
                target_file = _strip_code_ticks(cur[len("Target file:") :].strip())
                j += 1
            elif cur.startswith("Before:"):
                before_set = True
                before_val, _, j, err = _parse_fenced_yaml_or_none(
                    entry_lines, j, "Before", entry_id
                )
                if err:
                    errors.append(f"{proposal_path}: {err}")
            elif cur.startswith("After:"):
                after_set = True
                after_val, after_raw, j, err = _parse_fenced_yaml_or_none(
                    entry_lines, j, "After", entry_id
                )
                if err:
                    errors.append(f"{proposal_path}: {err}")
            else:
                j += 1

        if operation not in ("add", "modify", "remove"):
            errors.append(
                f"{proposal_path}: Delta {entry_id}: 'Operation:' must be add, modify, or remove (got {operation!r})"
            )
        if not _is_non_empty_str(target_file):
            errors.append(f"{proposal_path}: Delta {entry_id}: 'Target file:' is required")
        if not before_set:
            errors.append(f"{proposal_path}: Delta {entry_id}: missing 'Before:'")
        if not after_set:
            errors.append(f"{proposal_path}: Delta {entry_id}: missing 'After:'")

        entries.append(
            {
                "id": entry_id,
                "category": category,
                "operation": operation,
                "target_file": target_file,
                "before": before_val,
                "after": after_val,
                "after_raw": after_raw,
            }
        )
        i = entry_end

    return entries, errors


def apply_delta(
    data: dict[str, dict[str, dict[str, Any]]],
    entries: list[dict[str, Any]],
    ontology_dir: Path | None = None,
    sources: dict[str, Path] | None = None,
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
        target_file = entry.get("target_file")

        if category is None or op not in ("add", "modify", "remove"):
            continue
        if entry_id in seen_delta_ids:
            errors.append(f"Delta {entry_id}: duplicate delta entry for the same ID")
            continue
        seen_delta_ids.add(entry_id)

        resolved_target: Path | None = None
        if target_file is not None and ontology_dir is not None:
            resolved_target, tf_err = resolve_target_file(ontology_dir, target_file, category)
            if tf_err:
                errors.append(f"Delta {entry_id}: {tf_err}")
                continue

        bucket = merged[category]

        if op == "add":
            if entry_id in bucket:
                errors.append(f"Delta {entry_id}: cannot add; ID already exists in docs/ontology/")
                continue
            if before is not None:
                errors.append(f"Delta {entry_id}: 'add' operation must have 'Before: None'")
                continue
            if not isinstance(after, dict):
                errors.append(
                    f"Delta {entry_id}: 'add' operation requires a YAML mapping under 'After:'"
                )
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
            if (
                resolved_target is not None
                and sources is not None
                and entry_id in sources
                and sources[entry_id].resolve() != resolved_target.resolve()
            ):
                errors.append(
                    f"Delta {entry_id}: Target file '{target_file}' does not match canonical source '{sources[entry_id]}'"
                )
                continue
            if not isinstance(before, dict):
                errors.append(
                    f"Delta {entry_id}: 'modify' operation requires a YAML mapping under 'Before:'"
                )
                continue
            if bucket[entry_id] != before:
                errors.append(
                    f"Delta {entry_id}: 'Before' baseline does not match current canonical YAML in docs/ontology/"
                )
                continue
            if not isinstance(after, dict):
                errors.append(
                    f"Delta {entry_id}: 'modify' operation requires a YAML mapping under 'After:'"
                )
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
            if (
                resolved_target is not None
                and sources is not None
                and entry_id in sources
                and sources[entry_id].resolve() != resolved_target.resolve()
            ):
                errors.append(
                    f"Delta {entry_id}: Target file '{target_file}' does not match canonical source '{sources[entry_id]}'"
                )
                continue
            if not isinstance(before, dict):
                errors.append(
                    f"Delta {entry_id}: 'remove' operation requires a YAML mapping under 'Before:'"
                )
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


def verify_merged_delta(
    data: dict[str, dict[str, dict[str, Any]]],
    entries: list[dict[str, Any]],
    ontology_dir: Path | None = None,
    sources: dict[str, Path] | None = None,
) -> list[str]:
    """Verify that canonical ontology on disk matches every approved delta entry."""
    errors: list[str] = []
    seen_ids: set[str] = set()

    for entry in entries:
        entry_id = entry["id"]
        category = entry["category"]
        op = entry["operation"]
        after = entry["after"]
        target_file = entry.get("target_file")

        if category is None or op not in ("add", "modify", "remove"):
            continue
        if entry_id in seen_ids:
            errors.append(f"Delta {entry_id}: duplicate delta entry for the same ID")
            continue
        seen_ids.add(entry_id)

        resolved_target: Path | None = None
        if target_file is not None and ontology_dir is not None:
            resolved_target, tf_err = resolve_target_file(ontology_dir, target_file, category)
            if tf_err:
                errors.append(f"Delta {entry_id}: {tf_err}")
                continue

        bucket = data[category]

        if op in ("add", "modify"):
            if entry_id not in bucket:
                errors.append(
                    f"Verify merged {entry_id}: expected item to exist in canonical docs/ontology/ after '{op}'"
                )
                continue
            if not isinstance(after, dict):
                errors.append(
                    f"Verify merged {entry_id}: delta '{op}' is missing a valid 'After:' mapping"
                )
                continue
            if bucket[entry_id] != after:
                errors.append(
                    f"Verify merged {entry_id}: canonical YAML does not match approved 'After:' in proposal"
                )
                continue
            if (
                resolved_target is not None
                and sources is not None
                and entry_id in sources
                and sources[entry_id].resolve() != resolved_target.resolve()
            ):
                errors.append(
                    f"Verify merged {entry_id}: canonical item is in '{sources[entry_id]}', expected '{target_file}'"
                )
        elif op == "remove":
            if entry_id in bucket:
                errors.append(
                    f"Verify merged {entry_id}: expected item to be removed from canonical docs/ontology/"
                )

    return errors


def _format_list_item_yaml(
    item: dict[str, Any], raw_yaml: str | None = None, indent: str = "  "
) -> str:
    """Format a single ontology item as a YAML list entry under `<category>:`."""
    source_text = raw_yaml
    if source_text is not None:
        # Ensure raw_yaml actually parses identically to item before trusting it.
        try:
            reparsed = yaml.safe_load(source_text)
        except yaml.YAMLError:
            reparsed = None
        if reparsed != item:
            source_text = None

    if source_text is None:
        source_text = yaml.safe_dump(item, sort_keys=False, allow_unicode=True)

    raw_lines = source_text.splitlines()
    while raw_lines and raw_lines[0].strip() == "":
        raw_lines.pop(0)
    while raw_lines and raw_lines[-1].strip() == "":
        raw_lines.pop()

    # Dedent common leading whitespace
    non_empty = [ln for ln in raw_lines if ln.strip() != ""]
    common_indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty) if non_empty else 0
    dedented = [ln[common_indent:] if len(ln) >= common_indent else "" for ln in raw_lines]

    out_lines: list[str] = []
    for idx, ln in enumerate(dedented):
        if idx == 0:
            out_lines.append(f"{indent}- {ln}")
        elif ln == "":
            out_lines.append("")
        else:
            out_lines.append(f"{indent}  {ln}")
    return "\n".join(out_lines) + "\n"


def _locate_top_level_items(
    lines: list[str], category: str
) -> tuple[int, str, list[tuple[str, int, int]]] | None:
    """Locate `<category>:` header line, item indent, and (id, start_line, end_line) spans.

    Returns None if the file uses non-block YAML style and requires fallback serialization.
    """
    cat_line_idx: int | None = None
    for idx, ln in enumerate(lines):
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ln.startswith(f"{category}:"):
            rest = ln[len(category) + 1 :].strip()
            if rest and not rest.startswith("#") and rest != "[]":
                return None
            cat_line_idx = idx
            break
        # Another top-level key before category -> fallback
        if not ln[0].isspace():
            return None

    if cat_line_idx is None:
        return None

    # Find list item starts under `<category>:`
    item_starts: list[tuple[int, int]] = []  # (line_idx, indent_len)
    item_indent_len: int | None = None
    for idx in range(cat_line_idx + 1, len(lines)):
        ln = lines[idx]
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        leading = len(ln) - len(ln.lstrip(" "))
        if leading == 0 and not ln.startswith("- "):
            # Another top-level block
            return None
        if ln[leading:].startswith("- ") or ln[leading:] == "-":
            if item_indent_len is None:
                item_indent_len = leading
            if leading == item_indent_len:
                item_starts.append((idx, leading))

    indent_str = " " * (item_indent_len if item_indent_len is not None else 2)
    spans: list[tuple[str, int, int]] = []
    for k, (start_idx, _) in enumerate(item_starts):
        # End at the line before the next item (excluding leading comments belonging to next item)
        next_start = item_starts[k + 1][0] if k + 1 < len(item_starts) else len(lines)
        end_idx = next_start
        # Walk backwards over comments/blank lines immediately preceding the next item
        if k + 1 < len(item_starts):
            while end_idx > start_idx + 1 and (
                lines[end_idx - 1].strip() == "" or lines[end_idx - 1].lstrip().startswith("#")
            ):
                end_idx -= 1

        block_text = "\n".join(lines[start_idx:end_idx])
        try:
            parsed_list = yaml.safe_load(block_text)
        except yaml.YAMLError:
            return None
        if not isinstance(parsed_list, list) or len(parsed_list) != 1 or not isinstance(parsed_list[0], dict):
            return None
        item_id = parsed_list[0].get("id")
        if not _is_non_empty_str(item_id):
            return None
        spans.append((item_id, start_idx, end_idx))

    return cat_line_idx, indent_str, spans


def _edit_ontology_yaml_text(
    original_text: str | None,
    category: str,
    file_entries: list[dict[str, Any]],
    fallback_items: list[dict[str, Any]],
) -> str:
    """Apply add/modify/remove operations to a single ontology YAML file, preserving comments."""
    if original_text is None or original_text.strip() == "":
        parts = [f"{category}:\n"]
        for entry in file_entries:
            if entry["operation"] == "add":
                parts.append(_format_list_item_yaml(entry["after"], entry.get("after_raw"), "  "))
        return "".join(parts)

    lines = original_text.splitlines(keepends=True)
    raw_lines = [ln.rstrip("\r\n") for ln in lines]
    located = _locate_top_level_items(raw_lines, category)
    if located is None:
        return yaml.safe_dump({category: fallback_items}, sort_keys=False, allow_unicode=True)

    cat_line_idx, indent_str, spans = located
    span_by_id = {item_id: (s, e) for item_id, s, e in spans}

    # Build line replacements (bottom-up so indices remain valid)
    replacements: list[tuple[int, int, str]] = []
    adds: list[dict[str, Any]] = []
    removed_ids: set[str] = set()

    for entry in file_entries:
        op = entry["operation"]
        eid = entry["id"]
        if op == "modify":
            if eid not in span_by_id:
                return yaml.safe_dump({category: fallback_items}, sort_keys=False, allow_unicode=True)
            s, e = span_by_id[eid]
            replacements.append((s, e, _format_list_item_yaml(entry["after"], entry.get("after_raw"), indent_str)))
        elif op == "remove":
            if eid not in span_by_id:
                return yaml.safe_dump({category: fallback_items}, sort_keys=False, allow_unicode=True)
            s, e = span_by_id[eid]
            replacements.append((s, e, ""))
            removed_ids.add(eid)
        elif op == "add":
            adds.append(entry)

    # Apply modifications/removals in reverse line order
    new_lines = list(lines)
    for s, e, rep_text in sorted(replacements, key=lambda x: x[0], reverse=True):
        new_lines[s:e] = [rep_text] if rep_text else []

    remaining_count = len(spans) - len(removed_ids) + len(adds)
    if remaining_count == 0:
        # Preserve comments above `<category>:` and write `<category>: []`
        header_lines = [ln for ln in lines[:cat_line_idx]]
        header_lines.append(f"{category}: []\n")
        return "".join(header_lines)

    # Expand `<category>: []` if adding to an empty list file
    if adds and re.match(rf"^{re.escape(category)}:\s*\[\s*\]\s*(#.*)?$", raw_lines[cat_line_idx]):
        comment_part = ""
        m = re.search(r"(#.*)$", raw_lines[cat_line_idx])
        if m:
            comment_part = " " + m.group(1)
        new_lines[cat_line_idx] = f"{category}:{comment_part}\n"

    result = "".join(new_lines)
    if adds:
        if result and not result.endswith("\n"):
            result += "\n"
        for entry in adds:
            result += _format_list_item_yaml(entry["after"], entry.get("after_raw"), indent_str)

    return result


def list_new_objects(entries: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Return metadata for parsed delta entries that create a new O-* object."""
    new_objs: list[dict[str, str]] = []
    for entry in entries:
        if entry.get("category") == "objects" and entry.get("operation") == "add":
            after = entry.get("after")
            name = after.get("name", "") if isinstance(after, dict) else ""
            summary = after.get("summary", "") if isinstance(after, dict) else ""
            new_objs.append(
                {
                    "id": str(entry["id"]),
                    "name": str(name).strip() if isinstance(name, str) else "",
                    "summary": str(summary).strip() if isinstance(summary, str) else "",
                    "target_file": str(entry.get("target_file") or "").strip(),
                }
            )
    return new_objs


def format_new_object_notice(
    obj: dict[str, str], target_override: str | None = None
) -> str:
    """Format an explicit user-facing notice line for a newly created O-* object."""
    name_part = f" ({obj['name']})" if obj.get("name") else ""
    target = target_override if target_override is not None else obj.get("target_file", "")
    target_part = f" -> {target}" if target else ""
    summary_part = f": {obj['summary']}" if obj.get("summary") else ""
    return f"NOTICE: creating new object {obj['id']}{name_part}{target_part}{summary_part}"


def apply_delta_to_files(
    ontology_dir: Path,
    proposal_path: Path,
    dry_run: bool = False,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate and atomically apply a proposal's ## Ontology delta to docs/ontology/ files.

    Returns (file_actions, errors) where file_actions lists {path, created, operations, new_objects}.
    """
    data, sources, load_errors = load_ontology_with_sources(ontology_dir)
    if load_errors:
        return [], load_errors

    entries, parse_errors = parse_proposal_delta(proposal_path)
    if parse_errors:
        return [], parse_errors
    if not entries:
        return [], []

    # Require Target file on every entry for disk application
    target_paths: dict[str, Path] = {}
    tf_errors: list[str] = []
    for entry in entries:
        eid = entry["id"]
        cat = entry["category"]
        tf = entry.get("target_file")
        if cat is None:
            continue
        if not _is_non_empty_str(tf):
            tf_errors.append(
                f"Delta {eid}: 'Target file:' is required to apply delta to disk"
            )
            continue
        resolved, err = resolve_target_file(ontology_dir, tf, cat)
        if err or resolved is None:
            tf_errors.append(f"Delta {eid}: {err}")
            continue
        target_paths[eid] = resolved

    if tf_errors:
        return [], tf_errors

    expected_merged, apply_errors = apply_delta(
        data, entries, ontology_dir=ontology_dir, sources=sources
    )
    if apply_errors:
        return [], apply_errors

    val_errors = validate_ontology(expected_merged)
    if val_errors:
        return [], val_errors

    # Group entries by target file
    entries_by_file: dict[Path, list[dict[str, Any]]] = {}
    category_by_file: dict[Path, str] = {}
    for entry in entries:
        path = target_paths[entry["id"]]
        entries_by_file.setdefault(path, []).append(entry)
        category_by_file[path] = entry["category"]

    # Pre-render all file contents before writing anything
    rendered: dict[Path, str] = {}
    backups: dict[Path, str | None] = {}
    actions_report: list[dict[str, Any]] = []

    for path, file_entries in sorted(entries_by_file.items(), key=lambda kv: str(kv[0])):
        cat = category_by_file[path]
        existed = path.is_file()
        original_text = path.read_text(encoding="utf-8") if existed else None
        backups[path] = original_text

        # Build fallback item list for this specific file
        existing_ids_in_file = [
            eid for eid, src in sources.items() if src.resolve() == path.resolve()
        ]
        fallback_items: list[dict[str, Any]] = []
        removed_in_file = {e["id"] for e in file_entries if e["operation"] == "remove"}
        for eid in existing_ids_in_file:
            if eid not in removed_in_file and eid in expected_merged[cat]:
                fallback_items.append(expected_merged[cat][eid])
        for e in file_entries:
            if e["operation"] == "add":
                fallback_items.append(e["after"])

        rendered[path] = _edit_ontology_yaml_text(original_text, cat, file_entries, fallback_items)
        actions_report.append(
            {
                "path": str(path),
                "created": not existed,
                "operations": [f"{e['operation']}:{e['id']}" for e in file_entries],
                "new_objects": list_new_objects(file_entries),
            }
        )

    if dry_run:
        return actions_report, []

    # Write files and verify round-trip equivalence; rollback on any mismatch
    created_dirs: list[Path] = []
    try:
        for path, content in rendered.items():
            missing_dirs: list[Path] = []
            cur = path.parent
            while not cur.exists():
                missing_dirs.append(cur)
                if cur.parent == cur:
                    break
                cur = cur.parent
            for d in reversed(missing_dirs):
                d.mkdir()
                created_dirs.append(d)
            path.write_text(content, encoding="utf-8")

        reloaded, _, reload_errors = load_ontology_with_sources(ontology_dir)
        post_val_errors = [] if reload_errors else validate_ontology(reloaded)
        mismatch_errors: list[str] = []
        if not reload_errors and not post_val_errors and reloaded != expected_merged:
            mismatch_errors.append(
                "Post-apply verification failed: canonical ontology on disk does not match expected delta result"
            )
        all_post_errors = reload_errors + post_val_errors + mismatch_errors
        if all_post_errors:
            raise RuntimeError("\n".join(all_post_errors))
    except Exception as exc:
        # Rollback all touched files
        for path, orig in backups.items():
            if orig is None:
                if path.exists():
                    path.unlink()
            else:
                path.write_text(orig, encoding="utf-8")
        for d in reversed(created_dirs):
            try:
                d.rmdir()
            except OSError:
                pass
        return [], [f"Apply rolled back due to error: {exc}"]

    return actions_report, []


def parse_identity_fields(identity: Any) -> tuple[list[str], str | None]:
    """Parse an object's single or composite primary key declaration.

    Accepts:
    - A single non-empty attribute name string, e.g. ``"order_id"``.
    - A tuple string of 2+ distinct attribute names, e.g. ``"(chnot_path, line)"``.
    - A YAML list of 2+ distinct non-empty attribute name strings, e.g. ``["chnot_path", "line"]``.
    """
    if isinstance(identity, list):
        if len(identity) < 2 or not all(_is_non_empty_str(item) for item in identity):
            return [], "composite 'identity' list must contain at least 2 non-empty attribute names"
        fields = [item.strip() for item in identity]
        if len(set(fields)) != len(fields):
            return [], f"duplicate attribute in composite identity '{identity}'"
        return fields, None
    if _is_non_empty_str(identity):
        raw = identity.strip()
        if raw.startswith("(") or raw.endswith(")"):
            if not (raw.startswith("(") and raw.endswith(")")):
                return [], f"invalid composite identity tuple '{identity}'"
            parts = [part.strip() for part in raw[1:-1].split(",")]
            if len(parts) < 2 or any(not part for part in parts):
                return [], f"invalid composite identity tuple '{identity}'"
            if len(set(parts)) != len(parts):
                return [], f"duplicate attribute in composite identity '{identity}'"
            return parts, None
        return [raw], None
    return [], "missing non-empty string or composite identity"


def validate_ontology(data: dict[str, dict[str, dict[str, Any]]]) -> list[str]:
    """Validate schema, unknown fields, referential integrity, state machines, and anti-hollowing rules."""
    errors: list[str] = []

    objects = data["objects"]
    relations = data["relations"]
    actions = data["actions"]
    rules = data["rules"]

    # 1. Validate Objects
    for obj_id, obj in objects.items():
        _check_unknown_keys(obj, OBJECT_ALLOWED_KEYS, obj_id, errors)
        if not _is_non_empty_str(obj.get("name")):
            errors.append(f"{obj_id}: missing non-empty string 'name'")
        if not _is_non_empty_str(obj.get("summary")):
            errors.append(f"{obj_id}: missing non-empty string 'summary'")
        identity = obj.get("identity")
        id_fields, id_err = parse_identity_fields(identity)
        if id_err:
            errors.append(f"{obj_id}: {id_err}")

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
                attr_ctx = f"{obj_id}.{aname}" if _is_non_empty_str(aname) else f"{obj_id}.attributes[{idx}]"
                _check_unknown_keys(attr, ATTR_ALLOWED_KEYS, attr_ctx, errors)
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
                        errors.append(
                            f"{obj_id}.{aname}: enum attribute must have a non-empty string list 'values'"
                        )
                elif "values" in attr:
                    errors.append(
                        f"{obj_id}.{aname}: 'values' is only allowed when type is 'enum'"
                    )
                if "constraints" in attr and not _is_non_empty_str(attr.get("constraints")):
                    errors.append(f"{obj_id}.{aname}: 'constraints' must be a non-empty string")
                if "summary" in attr and not _is_non_empty_str(attr.get("summary")):
                    errors.append(f"{obj_id}.{aname}: 'summary' must be a non-empty string")

        if id_fields and attr_map:
            if len(id_fields) == 1:
                if id_fields[0] not in attr_map:
                    errors.append(
                        f"{obj_id}: identity '{id_fields[0]}' is not declared in attributes"
                    )
            else:
                for field in id_fields:
                    if field not in attr_map:
                        errors.append(
                            f"{obj_id}: identity attribute '{field}' is not declared in attributes"
                        )

        states = obj.get("states")
        if states is not None:
            if not isinstance(states, dict):
                errors.append(f"{obj_id}: 'states' must be a mapping")
            else:
                _check_unknown_keys(states, STATES_ALLOWED_KEYS, f"{obj_id}.states", errors)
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
                        errors.append(
                            f"{obj_id}: states.field '{field}' must be an enum attribute with values"
                        )
                    else:
                        state_values = set(fattr["values"])

                if not _is_non_empty_str(initial):
                    errors.append(f"{obj_id}: states.initial must be a non-empty string")
                elif state_values and initial not in state_values:
                    errors.append(f"{obj_id}: states.initial '{initial}' is not in {field}.values")

                if not isinstance(transitions, list) or not transitions:
                    errors.append(f"{obj_id}: states.transitions must be a non-empty list")
                else:
                    seen_transitions: set[tuple[Any, Any, Any]] = set()
                    adj: dict[str, set[str]] = {}
                    for tidx, tr in enumerate(transitions):
                        if not isinstance(tr, dict):
                            errors.append(f"{obj_id}: states.transitions[{tidx}] must be a mapping")
                            continue
                        _check_unknown_keys(
                            tr, TRANSITION_ALLOWED_KEYS, f"{obj_id}.states.transitions[{tidx}]", errors
                        )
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
                        key = (tr_from, tr_to, tr_via)
                        if key in seen_transitions:
                            errors.append(
                                f"{obj_id}: duplicate state transition ({tr_from} -> {tr_to} via {tr_via})"
                            )
                        seen_transitions.add(key)
                        if _is_non_empty_str(tr_from) and _is_non_empty_str(tr_to):
                            adj.setdefault(tr_from, set()).add(tr_to)

                        if not _is_non_empty_str(tr_via) or tr_via not in actions:
                            errors.append(
                                f"{obj_id}: states.transitions[{tidx}].via '{tr_via}' references unknown action"
                            )
                        else:
                            act = actions[tr_via]
                            if act.get("mutates") != "write":
                                errors.append(
                                    f"{obj_id}: states.transitions[{tidx}].via '{tr_via}' must be a write action (mutates: write)"
                                )
                            act_objs = set()
                            if _is_non_empty_str(act.get("target")):
                                act_objs.add(act["target"])
                            if isinstance(act.get("related_objects"), list):
                                act_objs.update(act["related_objects"])
                            if obj_id not in act_objs:
                                errors.append(
                                    f"{obj_id}: states.transitions[{tidx}].via '{tr_via}' does not target or relate to '{obj_id}'"
                                )

                    # Check state reachability from initial
                    if state_values and _is_non_empty_str(initial) and initial in state_values:
                        reachable = {initial}
                        queue = [initial]
                        while queue:
                            cur = queue.pop(0)
                            for nxt in adj.get(cur, ()):
                                if nxt in state_values and nxt not in reachable:
                                    reachable.add(nxt)
                                    queue.append(nxt)
                        unreachable = sorted(state_values - reachable)
                        if unreachable:
                            errors.append(
                                f"{obj_id}: unreachable state(s) from initial '{initial}': {', '.join(unreachable)}"
                            )

    # 2. Validate Relations
    for rel_id, rel in relations.items():
        _check_unknown_keys(rel, RELATION_ALLOWED_KEYS, rel_id, errors)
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
        if "inverse" in rel and not _is_non_empty_str(rel.get("inverse")):
            errors.append(f"{rel_id}: 'inverse' must be a non-empty string")

    # 3. Validate Actions
    for act_id, act in actions.items():
        if "rules" in act:
            errors.append(
                f"{act_id}: 'rules' field is not allowed on actions; link rules unidirectionally via Rule.applies_to"
            )
        unknown_act = sorted(set(act.keys()) - ACTION_ALLOWED_KEYS - {"rules"})
        if unknown_act:
            errors.append(
                f"{act_id}: unexpected field(s) {unknown_act} (allowed: {sorted(ACTION_ALLOWED_KEYS)})"
            )
        if not _is_non_empty_str(act.get("summary")):
            errors.append(f"{act_id}: missing non-empty string 'summary'")
        mutates = act.get("mutates")
        if mutates not in ALLOWED_MUTATES:
            errors.append(f"{act_id}: 'mutates' must be 'read' or 'write' (got {mutates!r})")

        target = act.get("target")
        if target is None:
            errors.append(f"{act_id}: action must specify 'target'")
        elif not _is_non_empty_str(target) or target not in objects:
            errors.append(f"{act_id}: 'target' ({target!r}) must reference an existing object")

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
        if mutates == "write" and idem is None:
            errors.append(f"{act_id}: write action must specify 'idempotency'")
        elif idem is not None:
            if idem == "non-idempotent":
                pass
            elif isinstance(idem, dict):
                _check_unknown_keys(idem, IDEMPOTENCY_ALLOWED_KEYS, f"{act_id}.idempotency", errors)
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
                seen_inputs: set[str] = set()
                for idx, inp in enumerate(inputs):
                    if not isinstance(inp, dict):
                        errors.append(f"{act_id}: inputs[{idx}] must be a mapping")
                        continue
                    iname = inp.get("name")
                    inp_ctx = f"{act_id}.inputs.{iname}" if _is_non_empty_str(iname) else f"{act_id}.inputs[{idx}]"
                    _check_unknown_keys(inp, INPUT_ALLOWED_KEYS, inp_ctx, errors)
                    if not _is_non_empty_str(iname):
                        errors.append(f"{act_id}: inputs[{idx}] missing non-empty 'name'")
                    elif iname in seen_inputs:
                        errors.append(f"{act_id}: duplicate input '{iname}'")
                    else:
                        seen_inputs.add(iname)
                    itype = inp.get("type")
                    if itype not in ALLOWED_ATTR_TYPES:
                        errors.append(f"{act_id}: inputs[{idx}] invalid type {itype!r}")
                    if not isinstance(inp.get("required"), bool):
                        errors.append(f"{act_id}: inputs[{idx}] 'required' must be a boolean")
                    if itype == "enum":
                        vals = inp.get("values")
                        if not isinstance(vals, list) or not vals or not all(_is_non_empty_str(v) for v in vals):
                            errors.append(
                                f"{act_id}: inputs[{idx}] enum input must have a non-empty string list 'values'"
                            )
                    elif "values" in inp:
                        errors.append(
                            f"{act_id}: inputs[{idx}] 'values' is only allowed when type is 'enum'"
                        )
                    if "summary" in inp and not _is_non_empty_str(inp.get("summary")):
                        errors.append(f"{act_id}: inputs[{idx}] 'summary' must be a non-empty string")

        for list_field in ("preconditions", "effects"):
            val = act.get(list_field)
            if val is not None:
                if not isinstance(val, list) or not all(_is_non_empty_str(item) for item in val):
                    errors.append(f"{act_id}: '{list_field}' must be a list of non-empty strings")

        failure_modes = act.get("failure_modes")
        if failure_modes is not None:
            if not isinstance(failure_modes, list):
                errors.append(f"{act_id}: 'failure_modes' must be a list")
            else:
                for idx, fm in enumerate(failure_modes):
                    if not isinstance(fm, dict):
                        errors.append(
                            f"{act_id}: failure_modes[{idx}] must be a mapping with 'condition' and 'outcome'"
                        )
                        continue
                    _check_unknown_keys(
                        fm, FAILURE_MODE_ALLOWED_KEYS, f"{act_id}.failure_modes[{idx}]", errors
                    )
                    if not _is_non_empty_str(fm.get("condition")) or not _is_non_empty_str(
                        fm.get("outcome")
                    ):
                        errors.append(
                            f"{act_id}: failure_modes[{idx}] must have non-empty 'condition' and 'outcome'"
                        )

    # 4. Validate Rules
    valid_targets = set(objects.keys()) | set(relations.keys()) | set(actions.keys())
    for rule_id, rule in rules.items():
        _check_unknown_keys(rule, RULE_ALLOWED_KEYS, rule_id, errors)
        kind = rule.get("kind")
        if kind not in ALLOWED_RULE_KINDS:
            errors.append(
                f"{rule_id}: invalid kind {kind!r} (allowed: {sorted(ALLOWED_RULE_KINDS)})"
            )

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
        if not isinstance(applies_to, list) or not applies_to:
            errors.append(f"{rule_id}: rule must declare a non-empty 'applies_to' list")
        elif not all(_is_non_empty_str(t) for t in applies_to):
            errors.append(f"{rule_id}: 'applies_to' must be a list of ontology IDs")
        else:
            for tid in applies_to:
                if tid not in valid_targets:
                    errors.append(
                        f"{rule_id}: applies_to references unknown ontology element '{tid}'"
                    )

        if kind in DOMAIN_RULE_KINDS:
            if "surface" in rule:
                errors.append(f"{rule_id}: 'surface' is only allowed on 'contract' rules")
        elif kind == "contract":
            surface = rule.get("surface")
            if surface not in ALLOWED_SURFACES:
                errors.append(
                    f"{rule_id}: contract rule must specify 'surface' in {sorted(ALLOWED_SURFACES)}"
                )

        check = rule.get("check")
        if check is not None:
            if not isinstance(check, dict):
                errors.append(f"{rule_id}: 'check' must be a mapping")
            else:
                _check_unknown_keys(check, RULE_CHECK_ALLOWED_KEYS, f"{rule_id}.check", errors)
                if "when" in check and not _is_non_empty_str(check.get("when")):
                    errors.append(f"{rule_id}: check.when must be a non-empty string")
                if not _is_non_empty_str(check.get("condition")):
                    errors.append(f"{rule_id}: check.condition must be a non-empty string")
                if not _is_non_empty_str(check.get("outcome")):
                    errors.append(f"{rule_id}: check.outcome must be a non-empty string")

    return errors


def compute_impact(
    data: dict[str, dict[str, dict[str, Any]]], target_ids: list[str]
) -> tuple[dict[str, set[str]], list[str]]:
    """Compute direct and transitive reverse dependents for target_ids.

    Distinguishes structural/rule dependencies (which propagate transitively) from
    state-transition `via` edges (Action -> Object), which mark the owning Object
    as impacted without propagating into unrelated Actions/Relations on that Object.
    """
    all_ids = (
        set(data["objects"].keys())
        | set(data["relations"].keys())
        | set(data["actions"].keys())
        | set(data["rules"].keys())
    )
    errors = [f"Unknown ontology ID: {tid}" for tid in target_ids if tid not in all_ids]
    if errors:
        return {"direct": set(), "transitive": set()}, errors

    # Structural & rule reverse dependencies (propagating)
    struct_rev: dict[str, set[str]] = {eid: set() for eid in all_ids}
    # State transition reverse dependencies: action -> object (terminal for propagation)
    state_rev: dict[str, set[str]] = {eid: set() for eid in all_ids}

    for obj_id, obj in data["objects"].items():
        states = obj.get("states")
        if isinstance(states, dict):
            for tr in states.get("transitions") or []:
                via = tr.get("via")
                if via in state_rev:
                    state_rev[via].add(obj_id)

    for rel_id, rel in data["relations"].items():
        for key in ("from", "to"):
            ref = rel.get(key)
            if ref in struct_rev:
                struct_rev[ref].add(rel_id)

    for act_id, act in data["actions"].items():
        target = act.get("target")
        if target in struct_rev:
            struct_rev[target].add(act_id)
        for oid in act.get("related_objects") or []:
            if oid in struct_rev:
                struct_rev[oid].add(act_id)

    for rule_id, rule in data["rules"].items():
        for ref in rule.get("applies_to") or []:
            if ref in struct_rev:
                struct_rev[ref].add(rule_id)

    seeds = set(target_ids)
    direct_struct: set[str] = set()
    direct_state: set[str] = set()
    for seed in seeds:
        direct_struct.update(struct_rev.get(seed, set()))
        direct_state.update(state_rev.get(seed, set()))
    direct_struct -= seeds
    direct_state -= seeds
    direct = direct_struct | direct_state

    # Only nodes reached structurally propagate further; state-only hits are terminal.
    propagated: set[str] = set(seeds) | direct_struct
    frontier: set[str] = set(direct_struct)
    transitive: set[str] = set()

    while frontier:
        nxt: set[str] = set()
        for node in frontier:
            for dep in struct_rev.get(node, set()):
                if dep not in seeds and dep not in direct:
                    transitive.add(dep)
                if dep not in propagated:
                    propagated.add(dep)
                    nxt.add(dep)
            for sdep in state_rev.get(node, set()):
                if sdep not in seeds and sdep not in direct:
                    transitive.add(sdep)
        frontier = nxt

    return {"direct": direct, "transitive": transitive}, []


def _expand_trace_files(trace_specs: list[str]) -> tuple[list[tuple[Path, str]], list[str]]:
    """Expand a list of directories, files, or glob patterns into (path, display_label) pairs."""
    collected: list[tuple[Path, str]] = []
    seen_paths: set[Path] = set()
    errors: list[str] = []

    for spec in trace_specs:
        has_glob = any(ch in spec for ch in ("*", "?", "["))
        if has_glob:
            matches = sorted(glob.glob(spec, recursive=True))
            if not matches:
                errors.append(f"Trace pattern matched no files: {spec}")
                continue
            for m in matches:
                p = Path(m)
                if p.is_file():
                    rp = p.resolve()
                    if rp not in seen_paths:
                        seen_paths.add(rp)
                        collected.append((p, str(p)))
                elif p.is_dir():
                    for root, dirs, files in os.walk(p):
                        dirs[:] = sorted(d for d in dirs if d not in SKIP_TRACE_DIRS)
                        for fname in sorted(files):
                            fpath = Path(root) / fname
                            if fpath.suffix.lower() in SKIP_TRACE_SUFFIXES:
                                continue
                            rp = fpath.resolve()
                            if rp not in seen_paths:
                                seen_paths.add(rp)
                                collected.append((fpath, str(fpath)))
        else:
            p = Path(spec)
            if not p.exists():
                errors.append(f"Tests path does not exist: {spec}")
                continue
            if p.is_file():
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    collected.append((p, str(p)))
            elif p.is_dir():
                for root, dirs, files in os.walk(p):
                    dirs[:] = sorted(d for d in dirs if d not in SKIP_TRACE_DIRS)
                    for fname in sorted(files):
                        fpath = Path(root) / fname
                        if fpath.suffix.lower() in SKIP_TRACE_SUFFIXES:
                            continue
                        rp = fpath.resolve()
                        if rp not in seen_paths:
                            seen_paths.add(rp)
                            rel = str(fpath.relative_to(p))
                            collected.append((fpath, rel))

    return collected, errors


def scan_trace(
    data: dict[str, dict[str, dict[str, Any]]],
    trace_specs: Path | list[str],
    ignore_ids: set[str],
) -> tuple[dict[str, Any], list[str]]:
    """Scan test paths/globs for A-* and R-* IDs and report coverage & unknown references."""
    specs = [str(trace_specs)] if isinstance(trace_specs, Path) else list(trace_specs)
    files, path_errors = _expand_trace_files(specs)
    if path_errors:
        return {}, path_errors

    required = set(data["actions"].keys()) | set(data["rules"].keys())
    unknown_ignores = sorted(ignore_ids - required)
    errors = [f"--ignore references unknown action/rule ID: {iid}" for iid in unknown_ignores]

    found_locations: dict[str, set[str]] = {}
    unknown_locations: dict[str, set[str]] = {}
    for fpath, label in files:
        try:
            content = fpath.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for match in TRACE_ID_RE.findall(content):
            if match in required:
                found_locations.setdefault(match, set()).add(label)
            else:
                unknown_locations.setdefault(match, set()).add(label)

    covered = sorted(found_locations.keys())
    ignored = sorted(required & ignore_ids)
    uncovered = sorted(required - set(found_locations.keys()) - ignore_ids)

    return {
        "required_count": len(required),
        "scanned_files": len(files),
        "covered": {k: sorted(found_locations[k]) for k in covered},
        "ignored": ignored,
        "uncovered": uncovered,
        "unknown": {k: sorted(unknown_locations[k]) for k in sorted(unknown_locations.keys())},
    }, errors
