# Topic Reference Skeleton

The starting point for a new Topic Reference project. Do not copy it by hand;
create a project with `tools/new_topic_reference.py`, which fills in the
project's names, renames the files that cannot be stored under their real names
here, generates the reading copy, and adds the shared templates as the
`process/` submodule:

```powershell
python tools/new_topic_reference.py ..\immunization-cds --visibility public `
    --title "Immunization CDS (ImmDS + HALO)" --topic 1 `
    --topic-name "Immunization CDS (ImmDS + HALO)" --assembly ImmunizationCDS
```

See [the Topic Reference guidance](../../guidance/TopicReference.md) for what a
Topic Reference is and what to do after the project is created.

## Files

| Path | Purpose |
|---|---|
| `project/` | Every new project. `Project.qmd` is renamed for the project, and `_gitignore` and `_github/` become `.gitignore` and `.github/`. |
| `profiles/public/` | Added for `--visibility public`: open licenses, code of conduct, community contribution guide, pull request template, GitHub Pages publishing workflow, and the published web-guide brief. |
| `profiles/workspace/` | Added for `--type workspace`: a contribution guide and briefs for a Workspace Topic Reference kept in a shared folder. Its fragments replace links to an InteropHub topic and repository with the workspace's location. The `_github/` and `_gitignore` files are not copied, and `process/` is a copy made by `tools/workspace_process.py`; with `--shared-process` there is no copy, and the project uses a `_process/` folder in a parent folder, shared with the projects beside it. |
| `profiles/private/` | Added for `--visibility private`: the restricted-use notice, contribution guide for the topic's readers, pull request template, and private web-guide brief. `--hosting local` (the default) omits publishing; `--hosting interophub` adds the hosted-guide workflow. |
| `profiles/<visibility>/fragments/` | Not copied. Each file is the value of the placeholder named after it, such as `REPOSITORY_RULES.txt` for `{{REPOSITORY_RULES}}`, for text that differs between public and private projects inside shared files. Both profiles must define the same fragments. |
| `optional/ideas/` | Added with `--with ideas`: `content/80-ideas.md`, the ideas register, assembled before the working decisions and labeled "Ideas" in the guide menu. |
| `optional/presentation/` | Added with `--with presentation`: scripts to set up and build a review deck with the shared PowerPoint template. The brief and slide source are copied from `templates/product/` and `templates/powerpoint/`. |

The project's scripts use its own `process/`, or else the nearest `_process/`
in a parent folder. `build.ps1` builds in a folder under the system temporary
folder with `tools/build_folder.py`: it mirrors the project's sources there,
renders there, writes every output there, and copies `output/` into the
project once at the end, so a sync client such as Dropbox cannot lock a file
mid-build. Only the reading copy, `CoreDocument.md`, is written in the
project. The Word reference document and filter are named for Quarto in
`_quarto-process.yml`, a profile written in the build folder with absolute
paths, so `_quarto.yml` does not name them.

Placeholders such as `{{TITLE}}` are replaced when a project is created.
Text the authors must write is marked with `CONFIRM` notes, which the content
check lists until they are resolved.

A Confluence product is not part of the skeleton yet. A project that publishes
Confluence pages adds a `products/confluence/` brief and manifest of its own.
