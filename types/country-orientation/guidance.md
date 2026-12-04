# The Country Orientation Type

A Country Orientation is a Topic Reference that orients its readers to one
country, or to an organization whose jurisdiction is regional, local, or
worldwide, before and while they work with it. It is the Standing Topic
Reference of a Country or Organization topic. The name does not say anything
about the status of the country or organization it describes.

It is public: anyone who may read its topic may read it, so it holds only
public information that is good to share. It is usually 20 to 30 pages.

## What it holds

| Part | Contents |
|---|---|
| Front section | Executive Summary (the subject for a reader who reads nothing else) and Scope, as in every Topic Reference |
| Primary infographic | The subject at a glance |
| Related Work | Related topics and other efforts, as in every Topic Reference |
| OS-1 to OS-6 | One chapter each, in order (see below) |
| OS-7 | Appendix: What We Don't Know, with the open questions about the subject |
| Working decisions | Decisions about the orientation itself, such as what it covers |
| One-page summary | A derived product: the orientation on one page |

The sections, by the ID each one's heading carries:

| Code | ID | Default title | Holds |
|---|---|---|---|
| OS-1 | `health-system` | Country and Health System | How care is organized and paid for, national and subnational authority, the digital health strategy |
| OS-2 | `immunization-program` | Immunization Program | Who runs it, the schedule, where vaccines are given, coverage, current campaigns |
| OS-3 | `information-systems` | Information Systems and Data Flow | Records and systems, individual or aggregate data, patient identity, historical doses |
| OS-4 | `standards-and-policy` | Coding, Standards, and Data Policy | Code systems, exchange standards and their governance, data protection, approval of digital tools |
| OS-5 | `whos-who` | Who's Who | Organizations, and people in the public roles public sources give them |
| OS-6 | `connections` | Where We Connect | Shared problems, what each side could offer and learn, international participation |
| OS-7 | `what-we-dont-know` | Appendix: What We Don't Know | Gaps, unconfirmed challenges, and open questions, most important first |

The ID is fixed; the title is a default. Retitle a section to suit the
subject or the readers, but keep its heading ID, such as
`# Where Our Programs Connect {#connections}`, so the type's checks and links
to it keep working.

## Rules

- **Every claim has a source and a confidence level,** so the reader can tell
  what to rely on and what to ask about.
  - *Source:* a link or citation to a public source, with the date of the
    source or the date it was read. Prefer primary sources, such as
    government and agency sites, international agencies' documents,
    peer-reviewed papers, and an organization's own site and filings. News
    and social media support a claim; they do not establish it. Cite the
    public sources themselves, not internal notes that found them.
  - *Inference:* a conclusion drawn by the writer, or by a research tool,
    rather than stated by a source, is labeled as an inference and never
    given CL-High.
  - *Confidence:* one of these levels, beside the claim or in its table row:

  | Level | Meaning |
  |---|---|
  | CL-High | Stated by a current primary source that someone has opened and read, or confirmed by a contact who has reviewed the text |
  | CL-Medium | Stated by a reliable secondary source, or by a primary source that is dated or was not opened |
  | CL-Low | A single weak source, an inference, or a research-tool finding that no one has checked |
  | CL-Unknown | Asked about but not found. "Not found" means nothing public was found, not that the claim is false |

  `check_content.py` fails on a level the type does not have, such as `CL-Hi`.
- **Each section says when its information is current to,** in a line
  directly under its heading: `**Current to:** 2026-12-01`. A section without
  one is reported (`CURRENT_TO_MISSING`).
- **Open questions about the subject go in OS-7,** the appendix What We Don't
  Know. The working decisions appendix holds only decisions and questions
  about the orientation itself.
- **People appear only in public roles,** as public sources give them.
- **Only what is published is in `content/`.** Notes, drafts, research, and
  anything not ready to release, or never to be released, stay in the working
  folders outside the Topic Reference. Material moves into `content/` once it
  is checked and good to share.

## Creating one

```powershell
python process/tools/new_topic_reference.py "<country folder>/orientation" `
    --visibility public --kept-in workspace --hosting interophub `
    --hub https://informatics.immregistries.org/hub `
    --reference-type country-orientation `
    --title "<Country>: Country Orientation" --topic <number> --topic-name "<Country>" `
    --location "<where the folder is kept>"
```

This creates the front section, Related Work, OS-1 to OS-6, the OS-7
appendix, the working decisions appendix, and a brief for the one-page
summary. It records `"referenceType": "country-orientation"` and the type's
version in `guide.json`.

## Changes to this type

The type's version is in `type.json`. When it changes, the change and how to
bring an orientation up to it are recorded in the templates' `CHANGELOG.md`.

- **Version 1** (templates v0.28.0): the sections OS-1 to OS-7, confidence
  levels, and current-to dates.
