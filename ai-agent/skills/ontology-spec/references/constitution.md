# Constitution Reference

Create `docs/constitution.md` only when it is missing and durable project-wide constraints are worth retaining. Include those constraints in the change proposal and obtain approval before creating the file; never copy the Ontology Spec workflow into it or create an empty constitution.

When `docs/constitution.md` already exists, honor its applicable constraints. Follow the governing instruction hierarchy if it conflicts with this skill; do not silently rewrite it.

## Template

```markdown
# <Project> Constitution

Record only durable project-wide constraints. The Ontology Spec skill defines its workflow and `docs/ontology/` defines domain semantics and testable rules; do not duplicate either here. Omit unused sections.

## Compatibility and supported environments

- <Supported interface, runtime, or environment and the compatibility guarantee to preserve.>

## Security and data constraints

- <Project-wide permission, ownership, retention, or data-handling constraint.>

## Required verification

- <Existing project check command, when it applies, and any required environment.>

## Other project constraints

- <A durable project rule not already captured above, with its reason.>
```
