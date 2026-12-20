# Lessons Learned Reference

Store each concrete problem or task in its own directory and each qualifying attempt in its own Markdown file:

```text
docs/lessons-learned/<topic-slug>/[outdated-]<failed-or-success>-<yyyy-mm-dd>-<attempt-slug>.md
```

## Rules

- **Naming**: Use `<topic-slug>` for one concrete problem or task and `<attempt-slug>` for the method tried. Set the outcome to `failed` or `success` with the date the result was confirmed. Multiple attempts may share a date, but every full path must be unique—use a more specific `<attempt-slug>` rather than overwriting an existing note.
- **When to record**: Record a failed or successful attempt only when it yields reusable knowledge. Keep failed notes even after a later approach succeeds. Skip routine activity with no reusable lesson and expected RED test failures.
- **Content**: Do not add YAML frontmatter, a topic index, or fields duplicating metadata already encoded in the path. State the conditions under which the result applies, concise evidence for the observed outcome, and what to repeat or avoid. Do not copy raw terminal transcripts, secrets, or routine logs.
- **Evidence boundary**: Keep verification evidence in the active `proposal.md`; a lesson note does not replace acceptance verification.
- **Outdated notes**: When a note is no longer applicable, preserve its contents, rename it with the `outdated-` prefix, and update repository references to the renamed path.

## Template

```markdown
# Context and goal

<Describe the situation, intended result, and conditions in which this lesson applies.>

# Attempt

<Describe the approach that was tried.>

# Outcome and evidence

<Describe the observed result and concise supporting evidence.>

# Applicability

<Describe the versions, environments, dependencies, assumptions, or other conditions under which the result applies.>

# Lesson

<State the known cause or remaining uncertainty and what to repeat or avoid.>
```
