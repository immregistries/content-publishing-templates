"""Topic Reference types: what a kind of Topic Reference holds, and the rules it meets.

A Topic Reference is the general document type. A Topic Reference type, such as
a Country Orientation, says what one kind of Topic Reference holds: its
sections, the rules every version must meet, and the products made from it.
Each type is a folder in types/ of the shared templates:

    types/<id>/type.json    the definition, read by the tools
    types/<id>/guidance.md  what the type holds and how to write it, for authors and agents

Types are public, like the rest of the templates. A type says that a kind of
document exists and what it holds; it never records a project's decisions,
names, or methods. A type fixes each section's ID (its heading ID and file
name); the title is only a default, so a project may retitle a section.

A project names its type in guide.json, with the version of the type it was
last brought up to:

    "referenceType": "country-orientation",
    "referenceTypeVersion": 1

A project without referenceType is of the general type. check_content.py
checks a project against its type on every run (see check()), and
new_topic_reference.py --reference-type creates the type's sections.

type.json:

    {
      "id": "country-orientation",          lowercase words joined by hyphens; the folder name
      "name": "Country Orientation",        shown in the guide in place of "Topic Reference"
      "version": 1,                          raised when the type's rules or sections change
      "description": "...",                  one or two sentences
      "topicTypes": ["Country"],             InteropHub topic types it is meant for (informational)
      "visibility": ["public"],              allowed guide.json visibility; omit for any
      "sections": [                          created in this order, after Related Work
        {"id": "health-system", "code": "OS-1", "title": "Country and Health System",
         "navLabel": "Health System", "purpose": "...", "appendix": false, "currentTo": true}
      ],
      "products": [{"id": "one-page-summary", "name": "One-page summary", "purpose": "..."}],
      "rules": {
        "confidenceLevels": ["CL-High", "CL-Medium", "CL-Low", "CL-Unknown"]
      }
    }

navLabel, the section bar's short label, is written to guide.json navLabels
when the section is created; it is optional. A section with "currentTo": true carries a line such as
"**Current to:** 2026-12-01", the date its information is current to.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

TYPES_DIR = Path(__file__).resolve().parent.parent / "types"
GENERAL = "general"
ID_PATTERN = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CODE_PATTERN = re.compile(r"[A-Z][A-Z0-9]*-\d+")
CURRENT_TO_PATTERN = re.compile(r"^\*\*Current to:\*\*\s+(\d{4}-\d{2}-\d{2})\b", re.MULTILINE)
CURRENT_TO_ANY_PATTERN = re.compile(r"^\*\*Current to:\*\*", re.MULTILINE)
# A confidence level is written as its code, such as CL-High; one that looks
# like a level but is not the type's is reported.
FENCE_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})")
# Appendix files are numbered 80 and up, chapters below 80.
FIRST_CHAPTER = 2
FIRST_APPENDIX = 85


@dataclass
class Section:
    id: str
    title: str
    purpose: str
    code: str | None = None
    nav_label: str | None = None
    appendix: bool = False
    current_to: bool = False


@dataclass
class ReferenceType:
    id: str
    name: str
    version: int
    description: str
    topic_types: list[str] = field(default_factory=list)
    visibility: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    products: list[dict] = field(default_factory=list)
    confidence_levels: list[str] = field(default_factory=list)
    folder: Path | None = None

    def file_names(self) -> dict[str, str]:
        """The content/ file name each section is created with, by section ID."""
        names = {}
        chapter, appendix = FIRST_CHAPTER, FIRST_APPENDIX
        for section in self.sections:
            if section.appendix:
                names[section.id] = f"{appendix:02d}-{section.id}.md"
                appendix += 1
            else:
                names[section.id] = f"{chapter:02d}-{section.id}.md"
                chapter += 1
        return names


class ReferenceTypeError(ValueError):
    """A type that cannot be found or whose definition is malformed."""


def available() -> list[str]:
    if not TYPES_DIR.is_dir():
        return []
    return sorted(path.name for path in TYPES_DIR.iterdir() if (path / "type.json").is_file())


def load(type_id: str, types_dir: Path | None = None) -> ReferenceType:
    folder = (types_dir or TYPES_DIR) / type_id
    path = folder / "type.json"
    if not ID_PATTERN.fullmatch(type_id or "") or not path.is_file():
        known = ", ".join(available()) or "none"
        raise ReferenceTypeError(f"unknown Topic Reference type {type_id!r}; the types are: {known}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ReferenceTypeError(f"types/{type_id}/type.json: {error}") from error
    return parse(data, type_id, folder)


def parse(data: dict, type_id: str, folder: Path | None = None) -> ReferenceType:
    where = f"types/{type_id}/type.json"
    problems = []
    if data.get("id") != type_id:
        problems.append(f"id must be {type_id!r}, the folder name")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        problems.append("name is required")
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        problems.append("version must be a whole number from 1")
    sections = []
    seen: set[str] = set()
    for index, item in enumerate(data.get("sections") or []):
        if not isinstance(item, dict):
            problems.append(f"sections[{index}] must be an object")
            continue
        section_id = item.get("id")
        if not isinstance(section_id, str) or not ID_PATTERN.fullmatch(section_id):
            problems.append(f"sections[{index}].id must be lowercase words joined by hyphens")
            continue
        if section_id in seen:
            problems.append(f"section {section_id!r} is listed twice")
        seen.add(section_id)
        code = item.get("code")
        if code is not None and not (isinstance(code, str) and CODE_PATTERN.fullmatch(code)):
            problems.append(f"section {section_id!r}: code must look like OS-1")
        if not isinstance(item.get("title"), str) or not item["title"].strip():
            problems.append(f"section {section_id!r}: title is required")
            continue
        sections.append(Section(
            id=section_id, title=item["title"].strip(), purpose=str(item.get("purpose", "")).strip(),
            code=code, nav_label=(str(item["navLabel"]).strip() or None) if item.get("navLabel") else None,
            appendix=bool(item.get("appendix")), current_to=bool(item.get("currentTo")),
        ))
    rules = data.get("rules") or {}
    levels = rules.get("confidenceLevels") or []
    if not isinstance(levels, list) or not all(isinstance(level, str) and level for level in levels):
        problems.append("rules.confidenceLevels must be a list of codes")
        levels = []
    visibility = data.get("visibility") or []
    if not set(visibility) <= {"public", "private"}:
        problems.append("visibility may hold only 'public' and 'private'")
    if problems:
        raise ReferenceTypeError(f"{where}: " + "; ".join(problems) + ".")
    return ReferenceType(
        id=type_id, name=data["name"].strip(), version=version,
        description=str(data.get("description", "")).strip(),
        topic_types=list(data.get("topicTypes") or []), visibility=list(visibility),
        sections=sections, products=list(data.get("products") or []),
        confidence_levels=list(levels), folder=folder,
    )


def of_config(config: dict, types_dir: Path | None = None) -> ReferenceType:
    """The type a project's guide.json names; the general type when it names none."""
    return load(config.get("referenceType") or GENERAL, types_dir)


def display_name(config: dict) -> str | None:
    """The type's name for the guide, or None for the general type or an unknown one."""
    type_id = config.get("referenceType")
    if not type_id or type_id == GENERAL:
        return None
    try:
        return load(type_id).name
    except ReferenceTypeError:
        return None


def _outside_fences(text: str) -> str:
    """The text with fenced code blocks blanked, so examples are not checked."""
    lines, fence = [], None
    for line in text.splitlines():
        match = FENCE_PATTERN.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1]:
                fence = None
            lines.append("")
            continue
        lines.append("" if fence is not None else line)
    return "\n".join(lines)


@dataclass
class TypeReport:
    failures: list[str] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)


def check(config: dict, chapters: dict[str, tuple[str, str]], assembled: set[str] | None,
          types_dir: Path | None = None) -> TypeReport:
    """Check a project against its type.

    chapters maps each chapter heading ID in content/ to (file, text);
    assembled is the set of content/ files, relative to the project root, that
    the assembly includes, or None when the project has no assembly.
    """
    report = TypeReport()
    try:
        reference_type = of_config(config, types_dir)
    except ReferenceTypeError as error:
        report.failures.append(f"guide.json: {error}")
        return report

    if reference_type.id != GENERAL:
        stated = config.get("referenceTypeVersion")
        if not isinstance(stated, int) or isinstance(stated, bool):
            report.failures.append(
                f"guide.json: referenceTypeVersion is required with referenceType; set it to "
                f"{reference_type.version} once the project meets version {reference_type.version} "
                f"of the {reference_type.name} type")
        elif stated > reference_type.version:
            report.failures.append(
                f"guide.json: referenceTypeVersion {stated} is newer than the {reference_type.name} "
                f"type in these templates (version {reference_type.version}); refresh the templates")
        elif stated < reference_type.version:
            report.warnings.append({
                "code": "REFERENCE_TYPE_BEHIND",
                "file": "guide.json",
                "message": f"this project meets version {stated} of the {reference_type.name} type; "
                           f"the templates have version {reference_type.version}. See the type's "
                           f"changes in process/CHANGELOG.md, bring the project up to it, and raise "
                           f"referenceTypeVersion.",
            })

    visibility = config.get("visibility")
    if reference_type.visibility and visibility and visibility not in reference_type.visibility:
        allowed = " or ".join(reference_type.visibility)
        report.failures.append(
            f"guide.json: a {reference_type.name} must be {allowed}, not {visibility}")

    for section in reference_type.sections:
        label = f"{section.code} " if section.code else ""
        if section.id not in chapters:
            report.failures.append(
                f"content/: the {reference_type.name} type needs the section {label}{section.title!r}, "
                f"a chapter with the heading ID {{#{section.id}}}; none was found")
            continue
        relative, text = chapters[section.id]
        if assembled is not None and relative not in assembled:
            report.failures.append(
                f"{relative}: the {reference_type.name} section {label}{section.title!r} is not "
                f"included in the assembly")
        body = _outside_fences(text)
        if section.current_to and not CURRENT_TO_PATTERN.search(body):
            message = ("has no \"**Current to:** YYYY-MM-DD\" line giving the date its "
                       "information is current to")
            if CURRENT_TO_ANY_PATTERN.search(body):
                message = "has a \"**Current to:**\" line without a date in the form YYYY-MM-DD"
            report.warnings.append({
                "code": "CURRENT_TO_MISSING",
                "file": relative,
                "message": f"the {reference_type.name} section {label.strip() or section.id} {message}.",
            })

    if reference_type.confidence_levels:
        prefix = reference_type.confidence_levels[0].split("-", 1)[0] + "-"
        pattern = re.compile(rf"(?<![\w-]){re.escape(prefix)}[A-Za-z]+\b")
        allowed_levels = set(reference_type.confidence_levels)
        for relative, text in sorted(set(chapters.values())):
            body = _outside_fences(text)
            for match in pattern.finditer(body):
                if match.group(0) not in allowed_levels:
                    line = body.count("\n", 0, match.start()) + 1
                    report.failures.append(
                        f"{relative}:{line}: {match.group(0)!r} is not a confidence level of the "
                        f"{reference_type.name} type ({', '.join(reference_type.confidence_levels)})")
    return report
