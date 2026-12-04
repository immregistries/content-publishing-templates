"""Chapter IDs and section-bar labels: the guide build and the content check."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_guide  # noqa: E402
import check_content  # noqa: E402


class ChapterHeading(unittest.TestCase):
    def test_a_heading_without_an_id_takes_the_file_name(self):
        self.assertEqual(
            ("Agent Skills {#skills}", "skills"),
            build_guide.chapter_heading("Agent Skills", Path("04-skills.md")))

    def test_a_heading_keeps_its_own_id(self):
        for heading, identifier in [
            ("Standard Operating Procedures {#sops}", "sops"),
            ("Why Agents Need Context {#why-context}", "why-context"),
            ("Agent Skills {.unnumbered #agent-skills}", "agent-skills"),
        ]:
            with self.subTest(heading):
                self.assertEqual((heading, identifier),
                                 build_guide.chapter_heading(heading, Path("02-why.md")))

    def test_an_id_goes_inside_an_attribute_block_without_one(self):
        self.assertEqual(
            ("Skills {#skills .unnumbered}", "skills"),
            build_guide.chapter_heading("Skills {.unnumbered}", Path("04-skills.md")))


class PreparedChapters(unittest.TestCase):
    def prepare(self, files: dict[str, str]) -> str:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "content").mkdir()
            paths = []
            for name, text in files.items():
                path = root / "content" / name
                path.write_text(text, encoding="utf-8")
                paths.append(path)
            return build_guide.prepared_markdown(root, paths, None, "main")

    def test_the_heading_id_is_not_repeated_and_links_to_the_file_reach_it(self):
        markdown = self.prepare({
            "01-intro.md": "# Intro\n\nSee [the reasons](02-why.md) and [one](02-why.md#cost).\n",
            "02-why.md": "# Why Agents Need Context {#why-context}\n\n## Cost {#cost}\n",
        })
        self.assertIn("# Why Agents Need Context {#why-context}\n", markdown)
        self.assertNotIn("{#why}", markdown)
        self.assertIn("[the reasons](#why-context)", markdown)
        self.assertIn("[one](#cost)", markdown)
        self.assertIn("# Intro {#intro}\n", markdown)

    @unittest.skipUnless(shutil.which("pandoc") or shutil.which("quarto"), "needs Pandoc")
    def test_the_built_heading_shows_no_id_text(self):
        markdown = self.prepare({"03-sops.md": "# Standard Operating Procedures {#sops}\n\nText.\n"})
        body = build_guide.body_html(markdown)
        sections = build_guide.guide_sections(body, {})
        self.assertEqual([{"id": "sops", "label": "Standard Operating Procedures", "appendix": False}],
                         sections)
        self.assertNotIn("{#", body)


class ContentChecks(unittest.TestCase):
    def check(self, files: dict[str, str], nav_labels: dict | None = None) -> list[dict]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "content").mkdir()
            for name, text in files.items():
                (root / "content" / name).write_text(text, encoding="utf-8")
            (root / "guide.json").write_text(json.dumps({"navLabels": nav_labels or {}}), encoding="utf-8")
            report = check_content.run_checks(root)
        self.assertEqual([], report.failures)
        return [warning for warning in report.coded_warnings
                if warning["code"] in ("CHAPTER_ID_MISMATCH", "SECTION_LABEL_LONG")]

    def test_a_heading_id_that_differs_from_the_file_name_warns(self):
        warnings = self.check({
            "02-why.md": "# Why {#why-context}\n",
            "03-sops.md": "# SOPs {#sops}\n",
            "04-skills.md": "# Skills\n",
        })
        self.assertEqual(1, len(warnings))
        self.assertEqual("CHAPTER_ID_MISMATCH", warnings[0]["code"])
        self.assertEqual("content/02-why.md", warnings[0]["file"])
        self.assertIn("'why-context'", warnings[0]["message"])
        self.assertIn("why-context.md", warnings[0]["message"])

    def test_links_to_a_chapter_by_its_own_id_resolve(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "content").mkdir()
            (root / "content" / "02-why.md").write_text("# Why {#why-context}\n", encoding="utf-8")
            self.assertIn("why-context", check_content.content_targets(root))
            self.assertNotIn("why", check_content.content_targets(root))

    def test_a_long_label_warns_unless_navlabels_shortens_it(self):
        files = {
            "00-executive-summary.md": "# Executive Summary\n",
            "03-sops.md": "# Standard Operating Procedures {#sops}\n",
            "04-short.md": "# Twenty-Four Characters\n",
            "90-working-decisions.md": "# Appendix: Working Decisions and Open Questions\n",
        }
        warnings = self.check(files, {"working-decisions": "Decisions"})
        self.assertEqual(["content/03-sops.md"], [warning["file"] for warning in warnings])
        self.assertIn("'Standard Operating Procedures' is 29 characters", warnings[0]["message"])
        self.assertIn('"navLabels": {"sops": "..."}', warnings[0]["message"])
        self.assertEqual([], self.check(files, {"working-decisions": "Decisions", "sops": "SOPs"}))

    def test_a_long_navlabel_warns(self):
        warnings = self.check({"03-sops.md": "# SOPs\n"}, {"sops": "Standard Operating Procedures"})
        self.assertEqual(1, len(warnings))
        self.assertIn('Shorten "sops" in navLabels', warnings[0]["message"])


if __name__ == "__main__":
    unittest.main()
