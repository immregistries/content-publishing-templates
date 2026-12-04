# Repository Instructions

## What this repository is

{{PROJECT_IDENTITY}}
{{GUIDE_ROLE}}

{{REPOSITORY_RULES}}

## Authority

- Markdown in `content/`, with `{{ASSEMBLY}}.qmd`, `_quarto.yml`, and cited
  assets, is the canonical source for the core document.
- `content/infographic.yml` is the canonical source of the primary
  infographic. Each label condenses the section its `ref` names and adds
  nothing to it; when a section changes, check the labels that refer to it.
- `{{ASSEMBLY}}.qmd` defines section order. `CoreDocument.md` is generated;
  never edit it directly.
- Files in `output/` are generated artifacts, not source.
- Comments made on the web guide, in GitHub issues, in meetings, or on other
  copies are review inputs. Adjudicate accepted changes into `content/`.
- When working through InteropHub comments after a review round, take the
  overall reviews for the current round first. `list_comments` marks them
  with `isReviewSummary` and `reviewRoundId`.

## Writing the source

- Keep the source concise. State each fact, rule, code, and decision in one
  place and link to it from elsewhere. Do not restate tables in prose, add
  recaps, or repeat the open-questions table in a section.
- The one exception is `content/00-executive-summary.md`, which may repeat
  the chapters for a reader who reads nothing else. Keep it to 150–550 words;
  the build fails above 650. `content/00-scope.md` has only In scope, Out of
  scope, and optionally Not yet decided. See "Executive Summary and Scope" in
  `process/guidance/TopicReference.md`.
- When the Author asks to mark a change for readers, put
  `<!-- changed vX.Y.Z: note -->` (add `feedback` after the version when
  feedback is wanted) on its own line before the block, using `version` in
  `guide.json`, the version being prepared. Delete markers the content check
  reports as stale after the Author raises `version` for the next release.
  See "Change markers" in `process/guidance/TopicReference.md`.
- Keep the document to six to seven chapters, not counting appendices. Merge
  short or related chapters and use second-level headings within them.
  Appendix headings begin "Appendix" and come after all other chapters.
- These limits apply to `content/` only. Derived products may repeat and
  expand as their audience needs.

## Status and certainty

- Until a maintainer releases a version as final, this is a working draft.
  Never describe it, or any part of it, as a standard, approved, balloted,
  adopted, or final unless a maintainer has said so.
- Working decisions are current positions for discussion. Record each in
  `content/90-working-decisions.md` with its basis.
- Do not silently introduce a new claim, decision, commitment, number, owner,
  date, or change in certainty. Mark it with `<!-- CONFIRM: ... -->` beside the
  affected text for human resolution.
- When sources conflict, record an open question rather than choosing silently.
  Later sources are not automatically more authoritative.
- If the project keeps an ideas register, `content/80-ideas.md`, add ideas
  there with their source, named by role and document, never by person. State
  each neutrally, and leave out raw notes and personal data. Do not turn an idea
  into a recommendation or a working decision without the Author. Never delete
  a row; sort it, or set it aside with the reason.

## Project boundaries

<!-- CONFIRM: State what this topic owns, what belongs to related topics or
projects, and any rules specific to this subject. -->

- Do not create clinical policy or silently settle open design questions.

## Shared templates

{{SHARED_TEMPLATES_RULE}}

## Validation

- After editing `content/` or `{{ASSEMBLY}}.qmd`, run
  `python process/tools/build_core_markdown.py --assembly {{ASSEMBLY}}.qmd`,
  then `validate.ps1`.
- Run `build.ps1` and open `output/guide/index.html` before any release.
- Review the `CONFIRM` list printed by the content check.
- Successful generation is a mechanical check, not editorial approval.
- Do not commit, push, tag, publish, or update InteropHub without explicit
  instruction.

## Publishing to InteropHub

{{AGENTS_PUBLISHING}}
