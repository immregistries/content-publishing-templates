"""Topic Reference types: definitions, creation, and the content check against a type."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "new_topic_reference.py"
sys.path.insert(0, str(ROOT / "tools"))

import check_content  # noqa: E402
import reference_types  # noqa: E402

ORIENTATION_IDS = ["health-system", "immunization-program", "information-systems", "standards-and-policy",
                   "whos-who", "connections", "what-we-dont-know"]


def create_orientation(target: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(target), "--no-git", "--title", "Sampleland: Country Orientation",
         "--topic", "9", "--topic-name", "Sampleland", "--reference-type", "country-orientation", *extra],
        capture_output=True, text=True,
    )


WORKSPACE = ["--visibility", "public", "--kept-in", "workspace", "--hosting", "interophub",
             "--hub", "https://example.test/hub", "--location", "Team Dropbox/Countries/Sampleland"]


class Definitions(unittest.TestCase):
    def test_every_type_in_the_templates_loads_and_has_guidance(self):
        self.assertIn("general", reference_types.available())
        self.assertIn("country-orientation", reference_types.available())
        for type_id in reference_types.available():
            with self.subTest(type_id):
                loaded = reference_types.load(type_id)
                self.assertEqual(type_id, loaded.id)
                self.assertTrue((ROOT / "types" / type_id / "guidance.md").is_file())

    def test_types_hold_no_project_names(self):
        # Types are public: they say a kind of document exists, never whose.
        for path in (ROOT / "types").rglob("*"):
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                for phrase in ["IVC", "Building Bridges", "facts.csv", "_DOCUMENTED", "_IDENTIFIED"]:
                    self.assertNotIn(phrase, text, f"{path.name} contains {phrase!r}")

    def test_country_orientation_sections(self):
        orientation = reference_types.load("country-orientation")
        self.assertEqual(ORIENTATION_IDS, [section.id for section in orientation.sections])
        self.assertEqual([f"OS-{n}" for n in range(1, 8)], [section.code for section in orientation.sections])
        self.assertEqual(["CL-High", "CL-Medium", "CL-Low", "CL-Unknown"], orientation.confidence_levels)
        names = orientation.file_names()
        self.assertEqual("02-health-system.md", names["health-system"])
        self.assertEqual("07-connections.md", names["connections"])
        self.assertEqual("85-what-we-dont-know.md", names["what-we-dont-know"])

    def test_technical_assistance_brief_sections(self):
        brief = reference_types.load("technical-assistance-brief")
        self.assertEqual("Technical Assistance Brief", brief.name)
        self.assertEqual(["the-question", "applying-the-answer"], [section.id for section in brief.sections])
        self.assertEqual(["TA-1", "TA-2"], [section.code for section in brief.sections])
        self.assertEqual(["private"], brief.visibility)
        self.assertEqual([], brief.confidence_levels)
        self.assertEqual({"the-question": "02-the-question.md", "applying-the-answer": "03-applying-the-answer.md"},
                         brief.file_names())

    def test_an_unknown_type_names_the_known_ones(self):
        with self.assertRaises(reference_types.ReferenceTypeError) as caught:
            reference_types.load("no-such-type")
        self.assertIn("country-orientation", str(caught.exception))

    def test_a_malformed_definition_is_refused(self):
        with self.assertRaises(reference_types.ReferenceTypeError) as caught:
            reference_types.parse({"id": "other", "name": "", "version": 0,
                                   "sections": [{"id": "Bad Id", "title": "X"}]}, "sample")
        message = str(caught.exception)
        for part in ["id must be 'sample'", "name is required", "version must be", "lowercase words"]:
            self.assertIn(part, message)


class CheckAgainstType(unittest.TestCase):
    def setUp(self):
        self.config = {"documentType": "Topic Reference", "visibility": "public",
                       "referenceType": "country-orientation", "referenceTypeVersion": 1}
        self.chapters = {}
        self.assembled = set()
        names = reference_types.load("country-orientation").file_names()
        for section_id, name in names.items():
            relative = f"content/{name}"
            self.chapters[section_id] = (relative, f"# Title {{#{section_id}}}\n\n**Current to:** 2026-12-01\n\n"
                                                   f"A claim (CL-High).\n")
            self.assembled.add(relative)

    def check(self):
        return reference_types.check(self.config, self.chapters, self.assembled)

    def test_a_complete_orientation_passes(self):
        report = self.check()
        self.assertEqual([], report.failures)
        self.assertEqual([], report.warnings)

    def test_a_missing_or_unassembled_section_fails(self):
        del self.chapters["whos-who"]
        self.assembled.discard("content/07-connections.md")
        failures = "\n".join(self.check().failures)
        self.assertIn("OS-5 \"Who's Who\"", failures)
        self.assertIn("{#whos-who}", failures)
        self.assertIn("content/07-connections.md: the Country Orientation section OS-6", failures)

    def test_an_unknown_confidence_level_fails_but_not_in_a_code_block(self):
        self.chapters["health-system"] = ("content/02-health-system.md",
                                          "# Health {#health-system}\n\n**Current to:** 2026-12-01\n\n"
                                          "A claim (CL-Hi).\n\n```\nCL-Example\n```\n")
        failures = self.check().failures
        self.assertEqual(1, len(failures))
        self.assertIn("content/02-health-system.md:5: 'CL-Hi' is not a confidence level", failures[0])

    def test_a_section_without_its_current_to_date_warns(self):
        self.chapters["connections"] = ("content/07-connections.md", "# Connections {#connections}\n\nText.\n")
        self.chapters["whos-who"] = ("content/06-whos-who.md", "# Who {#whos-who}\n\n**Current to:** soon\n")
        warnings = self.check().warnings
        self.assertEqual(["CURRENT_TO_MISSING", "CURRENT_TO_MISSING"], [w["code"] for w in warnings])
        self.assertIn("without a date", warnings[0]["message"])
        self.assertIn("has no", warnings[1]["message"])

    def test_type_version(self):
        del self.config["referenceTypeVersion"]
        self.assertIn("referenceTypeVersion is required", "\n".join(self.check().failures))
        self.config["referenceTypeVersion"] = 2
        self.assertIn("newer than", "\n".join(self.check().failures))
        with tempfile.TemporaryDirectory() as directory:
            types_dir = Path(directory)
            folder = types_dir / "country-orientation"
            folder.mkdir()
            definition = json.loads((ROOT / "types/country-orientation/type.json").read_text(encoding="utf-8"))
            definition["version"] = 3
            (folder / "type.json").write_text(json.dumps(definition), encoding="utf-8")
            report = reference_types.check(self.config, self.chapters, self.assembled, types_dir)
        self.assertEqual([], report.failures)
        self.assertEqual(["REFERENCE_TYPE_BEHIND"], [w["code"] for w in report.warnings])

    def test_visibility_and_unknown_type(self):
        self.config["visibility"] = "private"
        self.assertIn("must be public, not private", "\n".join(self.check().failures))
        self.config["referenceType"] = "no-such-type"
        self.assertIn("unknown Topic Reference type", "\n".join(self.check().failures))

    def test_the_general_type_adds_nothing(self):
        report = reference_types.check({"documentType": "Topic Reference"}, {}, set())
        self.assertEqual(([], []), (report.failures, report.warnings))


class CreateAndCheck(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def test_a_new_orientation_has_its_sections_and_passes_the_check(self):
        target = self.base / "sample-orientation"
        result = create_orientation(target, *WORKSPACE)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Created the public Standing Country Orientation", result.stdout)
        guide = json.loads((target / "guide.json").read_text(encoding="utf-8"))
        self.assertEqual("country-orientation", guide["referenceType"])
        self.assertEqual(1, guide["referenceTypeVersion"])
        self.assertEqual("Connections", guide["navLabels"]["connections"])
        self.assertEqual("What We Don't Know", guide["navLabels"]["what-we-dont-know"])
        assembly = (target / "SampleOrientation.qmd").read_text(encoding="utf-8")
        self.assertIn('subtitle: "A Country Orientation for community discussion"', assembly)
        order = [assembly.index(f"content/{name}") for name in
                 ["01-related-work.md", "02-health-system.md", "07-connections.md",
                  "85-what-we-dont-know.md", "90-working-decisions.md"]]
        self.assertEqual(sorted(order), order)
        self.assertIn("{#connections}", (target / "content/07-connections.md").read_text(encoding="utf-8"))
        self.assertTrue((target / "products/one-page-summary/brief.yml").is_file())
        self.assertIn("one-page-summary/", (target / "products/README.md").read_text(encoding="utf-8"))
        self.assertIn("85-what-we-dont-know.md", (target / "content/README.md").read_text(encoding="utf-8"))

        report = check_content.run_checks(target, ["LICENSE-CONTENT.md"])
        self.assertEqual([], report.failures)
        codes = [warning["code"] for warning in report.coded_warnings]
        self.assertEqual(7, codes.count("CURRENT_TO_MISSING"))
        self.assertNotIn("SECTION_LABEL_LONG", codes)

        built = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SampleOrientation.qmd"], capture_output=True, text=True)
        self.assertEqual(0, built.returncode, built.stdout + built.stderr)
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn('guide-document-type">Country Orientation<', html)
        manifest = json.loads(re.search(
            r'<script type="application/json" id="guide-build-manifest">(.*?)</script>', html, re.S).group(1))
        self.assertEqual("country-orientation", manifest["document"]["referenceType"])
        self.assertEqual(1, manifest["document"]["referenceTypeVersion"])

    def test_an_orientation_is_public_and_standing(self):
        result = create_orientation(self.base / "a", "--visibility", "private", "--owner", "example-org")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("must be public", result.stderr)
        result = subprocess.run(
            [sys.executable, str(TOOL), str(self.base / "b"), "--no-git", "--stage", "workspace",
             "--title", "B", "--location", "Team Dropbox/B", "--reference-type", "country-orientation"],
            capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("not created as a Workspace", result.stderr)
        result = create_orientation(self.base / "c", "--reference-type", "no-such-type", *WORKSPACE)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("unknown Topic Reference type", result.stderr)


class TechnicalAssistanceBrief(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def create(self, target: Path, visibility: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(TOOL), str(target), "--no-git", "--visibility", visibility,
             "--kept-in", "workspace", "--hosting", "interophub", "--hub", "https://example.test/hub",
             "--location", "Team Dropbox/Requests/Sample", "--title", "Sample Brief", "--topic", "9",
             "--topic-name", "Sample", "--reference-type", "technical-assistance-brief"],
            capture_output=True, text=True,
        )

    def test_a_new_brief_has_its_sections_and_passes_the_check(self):
        target = self.base / "sample-brief"
        result = self.create(target, "private")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Created the private Standing Technical Assistance Brief", result.stdout)
        guide = json.loads((target / "guide.json").read_text(encoding="utf-8"))
        self.assertEqual("technical-assistance-brief", guide["referenceType"])
        self.assertEqual(1, guide["referenceTypeVersion"])
        self.assertEqual("Question", guide["navLabels"]["the-question"])
        self.assertEqual("Applying It", guide["navLabels"]["applying-the-answer"])
        assembly = (target / "SampleBrief.qmd").read_text(encoding="utf-8")
        self.assertIn("A Technical Assistance Brief", assembly)
        order = [assembly.index(f"content/{name}") for name in
                 ["01-related-work.md", "02-the-question.md", "03-applying-the-answer.md",
                  "90-working-decisions.md"]]
        self.assertEqual(sorted(order), order)
        self.assertIn("{#applying-the-answer}",
                      (target / "content/03-applying-the-answer.md").read_text(encoding="utf-8"))

        report = check_content.run_checks(target, ["INTERNAL-USE.md"])
        self.assertEqual([], report.failures)
        codes = [warning["code"] for warning in report.coded_warnings]
        self.assertNotIn("CURRENT_TO_MISSING", codes)
        self.assertNotIn("SECTION_LABEL_LONG", codes)

    def test_a_brief_is_private(self):
        result = self.create(self.base / "public-brief", "public")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("must be private", result.stderr)


class EverythingInContentIsPublished(unittest.TestCase):
    def test_a_content_file_outside_the_assembly_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "content").mkdir()
            (root / "Sample.qmd").write_text("{{< include content/01-one.md >}}\n", encoding="utf-8")
            (root / "content" / "01-one.md").write_text("# One\n\nText.\n", encoding="utf-8")
            (root / "content" / "02-draft.md").write_text("# Draft\n\nNot ready.\n", encoding="utf-8")
            (root / "content" / "README.md").write_text("# Canonical Source\n", encoding="utf-8")
            failures = check_content.run_checks(root).failures
        self.assertEqual(1, len(failures), failures)
        self.assertIn("content/02-draft.md: not included in the assembly", failures[0])

    def test_without_an_assembly_nothing_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "content").mkdir()
            (root / "content" / "01-one.md").write_text("# One\n\nText.\n", encoding="utf-8")
            self.assertEqual([], check_content.run_checks(root).failures)


if __name__ == "__main__":
    unittest.main()
