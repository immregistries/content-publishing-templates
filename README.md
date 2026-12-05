# Topic Reference Kit

Shared, public templates and tools for source-first content projects: documents
whose authoritative source is Markdown, built into a complete core document and
reused in derived products such as presentations and web pages.

This repository is the public counterpart of AIRA's internal content publishing
process. It holds only what content projects need to build, and it may evolve
independently of the internal version.

> **Status:** Early and evolving. The templates carry AIRA branding, and public
> community projects keep it for now.
>
> This repository was named `content-publishing-templates` until v0.30.0.
> GitHub redirects the old URLs.

## What is here

```text
guidance/          the process, the conventions, and Topic References
templates/word/    Word reference document for Quarto builds (AIRA styles)
templates/product/ starting points for content modules, product briefs, and manifests
templates/guide/   web guide template: AIRA Web styles, layout, and comments
templates/topic-reference/ skeleton for a new Topic Reference project
templates/powerpoint/ rapid presentation template (AIRA styles) and example slide source
types/             Topic Reference types, such as the Country Orientation: sections and rules
tools/             build and validation tools shared by content projects
tests/             a minimal fixture project used to test the tools
```

Start with [the process](guidance/Process.md) and
[the conventions](guidance/Conventions.md).

## Start a Topic Reference

Most projects are Topic References: the current statement of where a topic
stands. A Standing Topic Reference is a lasting, versioned reference for an
InteropHub topic; a Workspace Topic Reference is kept in a shared folder while
the topic takes shape. Create one with the skeleton rather than by hand:

```powershell
python tools/new_topic_reference.py ..\my-topic --visibility public --title "My Topic" --topic 42 --topic-name "My Topic"
```

`--visibility` must match the InteropHub topic. A private Topic Reference also
needs `--owner`; it is built locally or hosted in InteropHub for people who
may see the topic, and carries a restricted-use notice, tied to its topic,
instead of open licenses. A Topic Reference, public or private, may instead be
kept in a shared folder with no repository (`--kept-in workspace --hosting interophub`)
and hosted in InteropHub; see
[Topic References](guidance/TopicReference.md#where-a-standing-topic-reference-is-kept).

For a Workspace, in or beside the folder that holds its working material:

```powershell
python tools/new_topic_reference.py "<folder>" --stage workspace --id my-topic --title "My Topic" --location "<shared folder path>"
```

Several workspaces in one folder can share one copy of the templates in a
`_process/` folder above them (`--shared-process`); see
[Sharing one copy of the templates](guidance/TopicReference.md#sharing-one-copy-of-the-templates).

A Topic Reference of a particular type, such as a Country Orientation or a
Technical Assistance Brief, is
created with `--reference-type <id>`, which adds the type's sections and
products and records the type in `guide.json`; see
[Topic Reference types](guidance/TopicReference.md#topic-reference-types).

See [Topic References](guidance/TopicReference.md) for what one contains and
the steps after the project is created.

## Use in a content project

Add this repository as a Git submodule at `process/`, pinned to a release tag:

```powershell
git submodule add https://github.com/immregistries/topic-reference-kit.git process
git -C process checkout v0.3.0
```

Clone a project that uses it with `git clone --recurse-submodules`, or run
`git submodule update --init` in an existing clone. A change here reaches a
project only when that project moves its pointer, rebuilds, reviews the output,
and commits. Do not edit or copy files under `process/` from within a project.

The project's `_quarto.yml` uses the Word reference document. (A Topic
Reference renders with `tools/build_folder.py`, which names it, with the Word
filter, in a profile it writes, `_quarto-process.yml`, so its `_quarto.yml`
does not.)

```yaml
format:
  docx:
    reference-doc: process/templates/word/aira-reference-document.docx
```

From the project root, the shared tools are run as:

```powershell
# Generate, or verify, the single-file GitHub reading copy, CoreDocument.md.
# The title and subtitle come from the assembly file's front matter.
python process/tools/build_core_markdown.py --assembly Project.qmd
python process/tools/build_core_markdown.py --assembly Project.qmd --check

# Check maintained Markdown for broken links, placeholders, and CONFIRM notes.
python process/tools/check_content.py

# Before quarto render, draw the primary infographic from content/infographic.yml
# into output/infographic.svg, .png, and .pdf. Needs an installed Chrome or Edge.
python process/tools/build_infographic.py

# After quarto render, give every Word table the template's table style, and
# place the primary infographic before the first chapter.
python process/tools/apply_word_table_style.py output/Project.docx
python process/tools/insert_word_infographic.py output/Project.docx

# Build the web guide (needs guide.json; see templates/guide/README.md).
# This is the published page; the Quarto HTML build is a review copy.
python process/tools/build_guide.py --assembly Project.qmd --version v0.1.0

# Upload a hosted guide to InteropHub, or save only its build manifest there
# for a guide hosted elsewhere. Needs INTEROPHUB_TOKEN. --check-token reports
# who the token acts as and whether it can publish this guide; --display and
# --comment-mode choose how InteropHub shows a release, and --settings-only
# sets them for a release already published.
python process/tools/publish_guide_to_hub.py --check-token
python process/tools/publish_guide_to_hub.py output/guide/index.html --label v0.1.0 --label latest
python process/tools/publish_guide_to_hub.py output/guide/index.html --manifest-only --label v0.1.0
python process/tools/publish_guide_to_hub.py --settings-only --label v0.1.0 --display current --comment-mode release

# Turn comment files downloaded from the guide into a review record.
python process/tools/import_guide_comments.py comments.json

# List derived products whose core has changed since their release, and
# fail on product sources that no longer exist.
python process/tools/check_products.py

# Build an editable PowerPoint deck from a JSON slide source, using template
# layouts and expressive slide patterns
# (needs python-pptx; see templates/powerpoint/README.md).
python process/tools/build_rapid_presentation.py --template "process/templates/powerpoint/AIRA Rapid Presentation Template.pptx" --source slides.json --output output/deck.pptx
```

Building Word and HTML output requires [Quarto](https://quarto.org/). The web
guide needs pandoc, either installed directly or the copy bundled with Quarto.
The tools require Python 3.12 or later. Only the PowerPoint generator needs a
third-party package, `python-pptx`, pinned in `requirements-pptx.txt`.

## Releases

Projects pin to tags such as `v0.1.0`. Changes to a template's appearance or to
a tool's behavior get a new tag and a note in [CHANGELOG.md](CHANGELOG.md).

To make a release:

1. Add the CHANGELOG entry, ending with an `**Upgrade impact:**` line:
   `none` (existing projects need not change), `rebuild` (move `process/`,
   rebuild, and republish), `config` (also edit
   `guide.json` or a workflow), or `content` (authors write or restructure
   content).
2. Update `VERSION` and add the release to the top of `process-releases.json`
   with its date, upgrade impact, and a one-sentence summary.
3. Run `validate.ps1`; `tools/process_release.py` fails when these disagree.
4. Tag the release.

Every guide's build manifest carries the whole release registry, so InteropHub
learns of a release when the first guide built with it is published.

## License

- Tools and other code are licensed under the [Apache License 2.0](LICENSE).
- Guidance and template text are licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- The licenses do not grant rights to use the AIRA name or brand to represent a
  document as an AIRA publication.
