# The Technical Assistance Brief Type

A Technical Assistance Brief is a Topic Reference that answers one
jurisdiction or partner's question. It gives the answer, idea, or proposed
approach in writing, so the requester and the people helping them can read
it, comment on it, and come back to it as the work goes on. It is the
Standing Topic Reference of its topic, usually a Technical Assistance topic.

It is private: only the people who may read its topic may read it, usually the
staff giving the assistance and, when they are invited, the requester's own
staff. It is usually 10 to 20 pages.

## How it differs from a general Topic Reference

| | General Topic Reference | Technical Assistance Brief |
|---|---|---|
| Written for | A community working on a topic | One requester and the people helping them |
| Starts from | The topic | The requester's question |
| Ends with | Working decisions and open questions | How the answer applies to the requester, then working decisions and open questions |
| Visibility | Public or private | Private |

An idea in a brief may later be useful to others. When it is, start or update
a general Topic Reference for it, written for the wider community, and link the
two in Related Work. Do not make the brief public.

## What it holds

| Part | Contents |
|---|---|
| Front section | Executive Summary (the answer for a reader who reads nothing else) and Scope, as in every Topic Reference |
| Primary infographic | The answer at a glance |
| Related Work | Related topics and other efforts, as in every Topic Reference |
| TA-1 | The Question |
| The answer | The topic's own chapters, as few as the answer needs |
| TA-2 | Applying the Answer |
| Working decisions | Decisions about the brief itself, and the open questions for the requester |

The sections, by the ID each one's heading carries:

| Code | ID | Default title | Holds |
|---|---|---|---|
| TA-1 | `the-question` | The Question | Who asked, what they asked, and their situation: systems, timelines, constraints, and what a good answer would let them do |
| TA-2 | `applying-the-answer` | Applying the Answer | What the answer would change for the requester, the choices it leaves to them, and suggested next steps |

The ID is fixed; the title is a default. Retitle a section to suit the
question or the readers, but keep its heading ID, such as
`# Value for the Migration {#applying-the-answer}`, so the type's checks and
links to it keep working.

`new_topic_reference.py` creates TA-1 and TA-2 one after the other. Put the
answer's own chapters between them, and rename TA-2's file so it comes after
them, keeping the ID in the name, such as `07-applying-the-answer.md`.

## Rules

- **State the question in the requester's terms,** as they asked it, before
  the answer reframes it. If the question changed during the work, say how.
- **Keep the answer general where it can be.** Write the model, idea, or
  approach in the topic's own chapters so that it would make sense to another
  reader; put what is particular to the requester in TA-1 and TA-2.
- **Say what is proposed and what is only an example.** Implementation
  details, such as tables, messages, or screens, are illustrations unless the
  brief says they are recommended.
- **Leave the requester's decisions to them.** TA-2 names the choices the
  answer leaves open; it does not make them.
- **Only what is ready to share is in `content/`.** Notes, earlier drafts,
  and material from the requester that is not for the brief stay in the
  working folders outside the Topic Reference.

## Creating one

```powershell
python process/tools/new_topic_reference.py "<folder>/<brief-id>" `
    --visibility private --kept-in workspace --hosting interophub `
    --hub https://informatics.immregistries.org/hub `
    --reference-type technical-assistance-brief `
    --title "<Title>" --topic <number> --topic-name "<Topic>" `
    --location "<where the folder is kept>"
```

This creates the front section, Related Work, TA-1, TA-2, and the working
decisions appendix. It records `"referenceType": "technical-assistance-brief"`
and the type's version in `guide.json`.

## Changes to this type

The type's version is in `type.json`. When it changes, the change and how to
bring a brief up to it are recorded in the templates' `CHANGELOG.md`.

- **Version 1** (templates v0.29.0): the sections TA-1 and TA-2, private
  visibility.
