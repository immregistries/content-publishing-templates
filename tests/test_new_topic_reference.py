"""Tests for tools/new_topic_reference.py: public and private profiles."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "new_topic_reference.py"
sys.path.insert(0, str(ROOT / "tools"))
from headless_browser import find_browser  # noqa: E402
PROFILES = ROOT / "templates" / "topic-reference" / "profiles"

PUBLIC_ONLY = [
    "LICENSE",
    "LICENSE-CONTENT.md",
    "CODE_OF_CONDUCT.md",
    ".github/workflows/publish-guide.yml",
]
PRIVATE_ONLY = ["INTERNAL-USE.md"]
# Phrases that belong only to a published, openly licensed project.
PUBLIC_PHRASES = [
    "github.io",
    "CC BY",
    "Apache",
    "developed in the open",
    "for community discussion",
    "published Topic Reference",
    "published page",
    "## Public repository",
    "publish-guide",
]


def create(target: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(target), "--no-git", "--title", "Sample Topic",
         "--topic", "7", "--topic-name", "Sample Topic", *extra],
        capture_output=True, text=True,
    )


def project_text(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in root.rglob("*")
        if path.is_file()
    }


class ProfileFiles(unittest.TestCase):
    def test_profiles_define_the_same_placeholders(self):
        names = {p: sorted(f.name for f in (PROFILES / p / "fragments").iterdir())
                 for p in ("public", "private", "public-workspace", "private-workspace", "workspace")}
        self.assertEqual(names["public"], names["private"])
        self.assertEqual(names["public"], names["private-workspace"])
        self.assertEqual(names["public"], names["public-workspace"])
        self.assertEqual(names["public"], names["workspace"])


class GenerateTopicReference(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_visibility_is_required(self):
        result = create(self.base / "sample-topic")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--visibility", result.stderr)

    def test_private_requires_owner(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "private")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--owner", result.stdout + result.stderr)
        self.assertFalse(target.exists())

    def test_public_project(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "public", "--with", "presentation")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        for name in PUBLIC_ONLY:
            self.assertIn(name, files)
        for name in PRIVATE_ONLY:
            self.assertNotIn(name, files)
        self.assertIn("https://immregistries.github.io/sample-topic/latest/", files["README.md"])
        self.assertIn("## Public repository", files["AGENTS.md"])
        guide = json.loads(files["guide.json"])
        self.assertEqual("Content licensed CC BY 4.0", guide["license"])
        self.assertEqual(7, guide["interophubTopic"])
        self.assertEqual("public", guide["visibility"])
        # Publishing fails before the Pages deploy without the secret, and saves
        # the build manifest after it. The document key comes from guide.json.
        workflow = files[".github/workflows/publish-guide.yml"]
        check = workflow.index("Check InteropHub token")
        self.assertLess(check, workflow.index("Publish to the gh-pages branch"))
        self.assertIn('if [ -z "$INTEROPHUB_TOKEN" ]', workflow[check:workflow.index("Publish to the gh-pages branch")])
        self.assertIn("exit 1", workflow[check:workflow.index("Publish to the gh-pages branch")])
        self.assertLess(workflow.index("Publish to the gh-pages branch"), workflow.index("--manifest-only"))
        self.assertIn('--hub "https://informatics.immregistries.org/hub"', workflow)
        self.assertNotIn("--document", workflow)
        self.assertNotIn("continue-on-error", workflow)
        self.assertNotIn("{{", workflow.replace("${{", ""))

    def test_private_project(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "private", "--owner", "example-org", "--with", "presentation")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        for name in PUBLIC_ONLY:
            self.assertNotIn(name, files)
        for name in PRIVATE_ONLY:
            self.assertIn(name, files)
        for name, text in files.items():
            for phrase in PUBLIC_PHRASES:
                self.assertNotIn(phrase, text, f"{name} contains {phrase!r}")
        self.assertIn("## Private repository", files["AGENTS.md"])
        self.assertIn("Do not enable GitHub Pages", files["AGENTS.md"])
        self.assertIn("Restricted to readers of InteropHub topic", files["README.md"])
        self.assertIn("Restricted to readers of InteropHub topic 7.", files["INTERNAL-USE.md"])
        self.assertIn("Write in `content/` only what every reader of the topic may see", files["AGENTS.md"])
        for name, text in files.items():
            self.assertNotIn("internal use only", text.lower(), name)
            self.assertNotIn("outside AIRA", text, name)
        self.assertIn('--include "INTERNAL-USE.md"', files["validate.ps1"])
        self.assertIn('--include "INTERNAL-USE.md"', files[".github/workflows/validate.yml"])
        guide = json.loads(files["guide.json"])
        self.assertEqual("https://github.com/example-org/sample-topic", guide["repository"])
        self.assertEqual(7, guide["interophubTopic"])
        self.assertEqual("local", guide["hosting"])
        self.assertEqual("private", guide["visibility"])
        self.assertEqual({"mode": "local"}, guide["comments"])
        self.assertEqual(
            "Restricted to readers of InteropHub topic 7; not for further distribution", guide["license"])

    def test_private_hosted_project(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "private", "--owner", "example-org", "--hosting", "interophub", "--hub", "https://example.test/hub")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        self.assertIn(".github/workflows/publish-guide.yml", files)
        guide = json.loads(files["guide.json"])
        self.assertEqual("interophub", guide["hosting"])
        self.assertEqual("interophub", guide["comments"]["mode"])
        self.assertEqual("sample-topic", guide["comments"]["document"])

    def test_ideas_register(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "public", "--with", "ideas")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        self.assertIn("content/80-ideas.md", files)
        qmd = files["SampleTopic.qmd"]
        self.assertLess(qmd.index("content/80-ideas.md"), qmd.index("content/90-working-decisions.md"))
        readme = files["content/README.md"]
        self.assertLess(readme.index("80-ideas.md"), readme.index("90-working-decisions.md"))
        self.assertIn("# Appendix: Ideas", files["CoreDocument.md"])
        self.assertEqual("Ideas", json.loads(files["guide.json"])["navLabels"]["ideas"])

        def check() -> subprocess.CompletedProcess:
            return subprocess.run(
                [sys.executable, str(ROOT / "tools" / "check_content.py"), "--root", str(target)],
                capture_output=True, text=True)

        result = check()
        self.assertEqual(0, result.returncode, result.stdout)
        register = target / "content" / "80-ideas.md"
        empty = register.read_text(encoding="utf-8")
        register.write_text(empty + (
            "| IDEA-001 | 2026-11-13 | Offer a summary table. | Partner planning notes | "
            "[Related work](01-related-work.md#related-work) | Open |\n"
            "| IDEA-002 | 2026-11-13 | Drop the survey. | Steering call summary | | "
            "Sorted: [scope](00-scope.md#scope) |\n"
            "| IDEA-003 | 2026-11-13 | Add a glossary. | Contractor draft | | Set aside: out of scope |\n"
        ), encoding="utf-8")
        result = check()
        self.assertEqual(0, result.returncode, result.stdout)
        self.assertIn("1 Open idea(s)", result.stdout)

        register.write_text(empty + (
            "| IDEA-001 | 2026-11-13 | One. | Notes | [Gone](01-related-work.md#no-such-section) | Open |\n"
            "| IDEA-001 | 13 Nov | Two. |  |  | Sorted |\n"
            "| IDEA-3 | 2026-11-13 | Three. | Notes |  | Maybe |\n"
            "| IDEA-004 | 2026-11-13 | Four. | Notes |  | Set aside |\n"
        ), encoding="utf-8")
        result = check()
        self.assertNotEqual(0, result.returncode)
        for problem in ("links to #no-such-section", "IDEA-001 is also used", "Date must be",
                        "needs its Source", "a Sorted idea links", "must look like IDEA-001",
                        "Status must begin with", "gives the reason"):
            self.assertIn(problem, result.stdout)

        register.write_text(empty.replace("| Chapter | Status |", "| Status |").replace(
            "|---|---|---|---|---|---|", "|---|---|---|---|---|"), encoding="utf-8")
        result = check()
        self.assertNotEqual(0, result.returncode)
        self.assertIn("the register's columns must be", result.stdout)

    def kept_in_workspace(self, target: Path, *extra: str) -> subprocess.CompletedProcess:
        return create(target, "--visibility", "private", "--kept-in", "workspace", "--hosting", "interophub",
                      "--hub", "https://example.test/hub", *extra)

    def test_private_project_kept_in_a_workspace(self):
        target = self.base / "sample-topic"
        result = self.kept_in_workspace(target, "--location", "Team Dropbox/Sample/sample-topic")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        self.assertFalse((target / ".git").exists())
        for name in PUBLIC_ONLY + [".gitignore", ".github/workflows/validate.yml"]:
            self.assertNotIn(name, files)
        for name in PRIVATE_ONLY:
            self.assertIn(name, files)
        for name, text in files.items():
            for phrase in PUBLIC_PHRASES + ["git submodule", "github.com/example-org"]:
                self.assertNotIn(phrase, text, f"{name} contains {phrase!r}")
        guide = json.loads(files["guide.json"])
        self.assertEqual("workspace", guide["keptIn"])
        self.assertEqual("v0.1.0", guide["version"])
        self.assertEqual("Team Dropbox/Sample/sample-topic", guide["location"])
        self.assertEqual(7, guide["interophubTopic"])
        self.assertNotIn("repository", guide)
        self.assertNotIn("stage", guide)
        self.assertEqual("interophub", guide["hosting"])
        self.assertEqual("interophub", guide["comments"]["mode"])
        self.assertIn("deliberately has no", files["README.md"])
        self.assertIn("## Kept in a workspace, without a repository", files["AGENTS.md"])
        self.assertIn("core_built", files["products/web-guide/brief.yml"])
        self.assertIn("Restricted to readers of InteropHub topic 7.", files["INTERNAL-USE.md"])
        for name, text in files.items():
            self.assertNotIn("internal use only", text.lower(), name)

        built = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SampleTopic.qmd"], capture_output=True, text=True)
        self.assertEqual(0, built.returncode, built.stdout + built.stderr)
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Version v0.1.0", html)
        self.assertIn("Kept in Team Dropbox/Sample/sample-topic", html)
        self.assertIn("Return to InteropHub", html)
        self.assertNotIn("Source on GitHub", html)

        del guide["version"]
        (target / "guide.json").write_text(json.dumps(guide), encoding="utf-8")
        built = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SampleTopic.qmd"], capture_output=True, text=True)
        self.assertNotEqual(0, built.returncode)
        self.assertIn("version must be a label", built.stderr)

    def test_public_project_kept_in_a_workspace(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "public", "--kept-in", "workspace", "--hosting", "interophub",
                        "--hub", "https://example.test/hub", "--location", "Team Dropbox/Sample/sample-topic")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Created the public Standing Topic Reference", result.stdout)
        files = project_text(target)
        self.assertFalse((target / ".git").exists())
        for name in PRIVATE_ONLY + ["LICENSE", "CODE_OF_CONDUCT.md", ".gitignore", ".github/workflows/validate.yml"]:
            self.assertNotIn(name, files)
        self.assertIn("CC BY 4.0", files["LICENSE-CONTENT.md"])
        for name, text in files.items():
            for phrase in ["Restricted to readers", "INTERNAL-USE", "github.com/", "github.io"]:
                self.assertNotIn(phrase, text, f"{name} contains {phrase!r}")
        guide = json.loads(files["guide.json"])
        self.assertEqual("public", guide["visibility"])
        self.assertEqual("workspace", guide["keptIn"])
        self.assertEqual("interophub", guide["hosting"])
        self.assertEqual("interophub", guide["comments"]["mode"])
        self.assertEqual("Content licensed CC BY 4.0", guide["license"])
        self.assertNotIn("referenceType", guide)
        self.assertIn("## Public, kept in a workspace without a repository", files["AGENTS.md"])
        self.assertIn("everything in\n  `content/` is published", files["AGENTS.md"])

        checked = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "check_content.py"), "--root", str(target),
             "--include", "LICENSE-CONTENT.md"], capture_output=True, text=True)
        self.assertEqual(0, checked.returncode, checked.stdout + checked.stderr)
        built = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SampleTopic.qmd"], capture_output=True, text=True)
        self.assertEqual(0, built.returncode, built.stdout + built.stderr)
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Version v0.1.0", html)
        self.assertIn("Content licensed CC BY 4.0", html)
        self.assertNotIn("Restricted to readers", html)

    def test_kept_in_workspace_is_only_for_hosted_projects(self):
        location = ["--location", "Team Dropbox/Sample/sample-topic"]
        cases = [
            (create(self.base / "a", "--visibility", "public", "--kept-in", "workspace", *location), "--hosting"),
            (create(self.base / "b", "--visibility", "private", "--kept-in", "workspace", *location), "interophub"),
            (self.kept_in_workspace(self.base / "c", "--owner", "example-org", *location), "--owner"),
            (self.kept_in_workspace(self.base / "d"), "--location"),
            (create(self.base / "e", "--visibility", "private", "--owner", "example-org", *location), "--location"),
        ]
        for result, message in cases:
            self.assertNotEqual(0, result.returncode)
            self.assertIn(message, result.stdout + result.stderr)



def create_workspace(target: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(target), "--stage", "workspace", "--title", "Sample Idea",
         "--location", "Team Dropbox/Ideas/Sample Idea", *extra],
        capture_output=True, text=True,
    )


class GenerateWorkspaceTopicReference(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_workspace_in_a_working_folder(self):
        target = self.base / "Sample Idea"
        target.mkdir()
        (target / "notes.txt").write_text("Working notes.\n", encoding="utf-8")
        result = create_workspace(target, "--id", "sample-idea", "--no-git")
        self.assertEqual(0, result.returncode, result.stderr)
        files = project_text(target)
        self.assertEqual("Working notes.\n", files["notes.txt"])
        for name in PUBLIC_ONLY + PRIVATE_ONLY + [".gitignore", ".github/workflows/validate.yml"]:
            self.assertNotIn(name, files)
        for name, text in files.items():
            for phrase in PUBLIC_PHRASES + ["InteropHub topic 7", "git submodule"]:
                self.assertNotIn(phrase, text, f"{name} contains {phrase!r}")
        guide = json.loads(files["guide.json"])
        self.assertEqual("workspace", guide["stage"])
        self.assertEqual("Team Dropbox/Ideas/Sample Idea", guide["location"])
        self.assertNotIn("interophubTopic", guide)
        self.assertNotIn("repository", guide)
        self.assertIn("Workspace Topic Reference", files["AGENTS.md"])
        self.assertIn("Team Dropbox/Ideas/Sample Idea", files["sources/README.md"])

        built = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SampleIdea.qmd"], capture_output=True, text=True)
        self.assertEqual(0, built.returncode, built.stdout + built.stderr)
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Workspace build ", html)
        self.assertIn("Kept in Team Dropbox/Ideas/Sample Idea", html)
        self.assertNotIn("Return to InteropHub", html)

    def test_workspace_gets_a_copy_of_the_shared_templates(self):
        target = self.base / "sample-idea"
        result = create_workspace(target, "--process-ref", "HEAD")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue((target / "process" / "tools" / "build_guide.py").is_file())
        self.assertFalse((target / "process" / "tests").exists())
        self.assertFalse((target / ".git").exists())
        self.assertIn("Commit: ", (target / "process" / "PROCESS-VERSION.txt").read_text(encoding="utf-8"))

    def test_workspace_does_not_replace_existing_files(self):
        target = self.base / "sample-idea"
        target.mkdir()
        (target / "README.md").write_text("Mine.\n", encoding="utf-8")
        result = create_workspace(target, "--no-git")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("README.md", result.stdout + result.stderr)
        self.assertEqual(["README.md"], [p.name for p in target.iterdir()])

    def test_workspace_rejects_topic_and_needs_location(self):
        result = create_workspace(self.base / "sample-idea", "--visibility", "private", "--no-git")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Standing", result.stderr)
        result = create_workspace(self.base / "sample-idea", "--kept-in", "workspace", "--no-git")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--kept-in", result.stderr)
        result = subprocess.run(
            [sys.executable, str(TOOL), str(self.base / "sample-idea"), "--stage", "workspace",
             "--title", "Sample Idea", "--no-git"], capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--location", result.stderr)

    def test_type_is_the_old_name_of_stage(self):
        result = subprocess.run(
            [sys.executable, str(TOOL), str(self.base / "sample-idea"), "--type", "workspace",
             "--title", "Sample Idea", "--location", "Team Dropbox/Ideas/Sample Idea", "--no-git"],
            capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--type is now --stage", result.stdout)
        self.assertEqual("workspace", json.loads(
            (self.base / "sample-idea" / "guide.json").read_text(encoding="utf-8"))["stage"])
        result = subprocess.run(
            [sys.executable, str(TOOL), str(self.base / "other-idea"), "--type", "workspace",
             "--stage", "standing", "--title", "Other Idea", "--no-git"], capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("give only --stage", result.stderr)

    def test_folder_name_that_is_not_an_id_needs_id(self):
        result = create_workspace(self.base / "Sample Idea", "--no-git")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("--id", result.stderr)


class PublishingInstructions(unittest.TestCase):
    """AGENTS.md tells an agent what it may do in InteropHub and what to ask the author."""

    HUB = "https://informatics.immregistries.org/hub"
    TOPIC_URL = HUB + "/es/topic/7"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def section(self, result, target):
        self.assertEqual(0, result.returncode, result.stderr)
        agents = (target / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(1, agents.count("## Publishing to InteropHub"))
        return agents.split("## Publishing to InteropHub", 1)[1]

    def assertAuthorSteps(self, section, hub, result):
        for phrase in ("`INTEROPHUB_TOKEN`", "never ask the author to paste it", "--check-token",
                       "Pass them on as written", "Author preset", f"({hub}/account, Access tokens)",
                       f"({self.TOPIC_URL}) or its space admin", "--display", "--comment-mode", "--settings-only",
                       "`current`", "`authors_only`", "`release`", "`closed`",
                       f"{hub}/help/topic-reference-authors"):
            self.assertIn(phrase, section)
        self.assertIn(f"{hub}/help/topic-reference-authors", result.stdout)
        self.assertIn("AGENTS.md", result.stdout)

    def test_public(self):
        target = self.base / "sample-topic"
        result = create(target, "--visibility", "public", "--no-git")
        section = self.section(result, target)
        self.assertAuthorSteps(section, self.HUB, result)
        self.assertIn(f"--check-token --hub {self.HUB}", section)
        self.assertIn("gh secret set INTEROPHUB_TOKEN", section)
        self.assertIn("`publish-guide.yml`", section)

    def test_private_local_and_hosted(self):
        local_target = self.base / "local-topic"
        local = create(local_target, "--visibility", "private", "--owner", "example-org", "--no-git")
        section = self.section(local, local_target)
        self.assertAuthorSteps(section, self.HUB, local)
        self.assertIn(f"--manifest-only --hub {self.HUB} --label v0.4.0", section)
        hosted_target = self.base / "hosted-topic"
        hosted = create(hosted_target, "--visibility", "private", "--owner", "example-org", "--no-git",
                        "--hosting", "interophub", "--hub", "https://example.test/hub/")
        section = self.section(hosted, hosted_target)
        self.assertAuthorSteps(section, "https://example.test/hub", hosted)
        self.assertIn("--label v0.4.0 --label latest", section)
        self.assertIn("gh secret set INTEROPHUB_TOKEN", section)

    def test_private_kept_in_a_workspace(self):
        target = self.base / "kept-topic"
        result = create(target, "--visibility", "private", "--kept-in", "workspace", "--hosting", "interophub",
                        "--hub", "https://example.test/hub", "--location", "Team Dropbox/Sample/kept-topic", "--no-git")
        section = self.section(result, target)
        self.assertAuthorSteps(section, "https://example.test/hub", result)
        self.assertIn("no repository, secret, or workflow", section)
        self.assertNotIn("gh secret", section)

    def test_workspace(self):
        target = self.base / "Sample Idea"
        result = create_workspace(target, "--id", "sample-idea", "--no-git")
        section = self.section(result, target)
        self.assertIn("needs no access token", section)
        self.assertNotIn("--check-token", section)
        self.assertNotIn("INTEROPHUB_TOKEN", result.stdout)


class PrimaryInfographic(unittest.TestCase):
    """Both profiles create, check, and build a starter primary infographic."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def check(self, visibility: str, *extra: str) -> Path:
        target = self.base / f"sample-{visibility}"
        result = create(target, "--visibility", visibility, *extra)
        self.assertEqual(0, result.returncode, result.stderr)
        for name in ("content/infographic.yml", "products/infographic/brief.yml"):
            self.assertTrue((target / name).is_file(), name)
        self.assertIn("build_infographic.py", (target / "build.ps1").read_text(encoding="utf-8"))
        self.assertIn("insert_word_infographic.py", (target / "build.ps1").read_text(encoding="utf-8"))

        check = subprocess.run([sys.executable, str(ROOT / "tools" / "check_content.py"), "--root", str(target)],
                               capture_output=True, text=True)
        self.assertEqual(0, check.returncode, check.stdout)
        self.assertIn("content/infographic.yml:", check.stdout)
        self.assertIn("CONFIRM starter text", check.stdout)

        guide = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--root", str(target),
             "--assembly", "SamplePublic.qmd" if visibility == "public" else "SamplePrivate.qmd",
             "--version", "v0.1.0"], capture_output=True, text=True)
        self.assertEqual(0, guide.returncode, guide.stdout + guide.stderr)
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<figure class="guide-infographic" id="guide-infographic">', html)
        self.assertIn('href="#in-scope"', html)

        if find_browser():
            build = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "build_infographic.py"), "--root", str(target),
                 "--version", "v0.1.0"], capture_output=True, text=True)
            self.assertEqual(0, build.returncode, build.stdout + build.stderr)
            for suffix in ("svg", "png", "pdf"):
                self.assertTrue((target / "output" / f"infographic.{suffix}").is_file(), suffix)
        return target

    def test_public_infographic(self):
        target = self.check("public")
        svg = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        self.assertIn("https://informatics.immregistries.org/hub/es/topic/7", svg)
        self.assertIn("Content licensed CC BY 4.0", svg)

    def test_private_infographic(self):
        target = self.check("private", "--owner", "example-org")
        self.assertIn("topic_link: false", (target / "content" / "infographic.yml").read_text(encoding="utf-8"))
        html = (target / "output" / "guide" / "index.html").read_text(encoding="utf-8")
        figure = html[html.index('<figure class="guide-infographic"'):html.index("</figure>")]
        self.assertIn("Restricted to readers of InteropHub topic 7", figure)
        self.assertNotIn("informatics.immregistries.org/hub/es/topic/7", figure)

    def test_unresolved_reference_fails_the_check(self):
        target = self.base / "sample-topic"
        self.assertEqual(0, create(target, "--visibility", "public").returncode)
        spec = target / "content" / "infographic.yml"
        spec.write_text(spec.read_text(encoding="utf-8").replace("ref: related-work", "ref: no-such-heading"),
                        encoding="utf-8")
        check = subprocess.run([sys.executable, str(ROOT / "tools" / "check_content.py"), "--root", str(target)],
                               capture_output=True, text=True)
        self.assertNotEqual(0, check.returncode)
        self.assertIn("'no-such-heading' does not match", check.stdout)

    def test_missing_specification_fails_the_check(self):
        target = self.base / "sample-topic"
        self.assertEqual(0, create(target, "--visibility", "public").returncode)
        (target / "content" / "infographic.yml").unlink()
        check = subprocess.run([sys.executable, str(ROOT / "tools" / "check_content.py"), "--root", str(target)],
                               capture_output=True, text=True)
        self.assertNotEqual(0, check.returncode)
        self.assertIn("content/infographic.yml is missing", check.stdout)


if __name__ == "__main__":
    unittest.main()
