"""Tests for tools/workspace_process.py: shared _process/ copies and switching to them."""

import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "workspace_process.py"
NEW = ROOT / "tools" / "new_topic_reference.py"
SKELETON = ROOT / "templates" / "topic-reference"
sys.path.insert(0, str(ROOT / "tools"))
import workspace_process  # noqa: E402

# Scripts and _quarto.yml as the skeleton made them before v0.23.0, trimmed.
OLD_BUILD = """$ErrorActionPreference = 'Stop'

if (-not (Test-Path .\\process\\templates\\word\\aira-reference-document.docx)) {
    throw "Shared templates are missing from process/. See Build in README.md."
}

$python = Get-Command python -ErrorAction Stop
& $python.Source .\\process\\tools\\build_core_markdown.py --assembly Sample.qmd

$quarto = Get-Command quarto -ErrorAction Stop
& $quarto.Source render
"""
OLD_PRESENTATION = """$ErrorActionPreference = 'Stop'

& $python .\\process\\tools\\build_rapid_presentation.py `
    --template '.\\process\\templates\\powerpoint\\AIRA Rapid Presentation Template.pptx' `
    --output '.\\output\\sample-review.pptx'
"""
OLD_QUARTO = """format:
  docx:
    toc: true
    reference-doc: process/templates/word/aira-reference-document.docx
    # Change markers, the status notice, What changed, and the Scope table.
    filters:
      - process/templates/word/topic-reference.lua
  html:
    toc: true
"""


# The skeleton's build.ps1 at v0.23.0, which --update-build upgrades; None
# where the tag was not fetched, as in a shallow CI checkout.
V0_23_BUILD = workspace_process.upgradable_skeleton()


def fill(skeleton: str) -> str:
    """A skeleton build.ps1 filled in as new_topic_reference.py would."""
    return (skeleton.replace("\r\n", "\n").replace("{{ASSEMBLY}}", "SampleTopic")
            .replace("{{BUILD_MESSAGE}}", "Open output/guide/index.html."))


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], capture_output=True, text=True)


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


class FindShared(unittest.TestCase):
    def test_nearest_parent_with_tools(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            project = base / "a" / "b" / "project"
            project.mkdir(parents=True)
            self.assertIsNone(workspace_process.find_shared(project))
            (base / "_process" / "tools").mkdir(parents=True)
            self.assertEqual((base / "_process").resolve(), workspace_process.find_shared(project))
            # A _process/ without tools is passed over; a nearer one with tools wins.
            (base / "a" / "b" / "_process").mkdir()
            self.assertEqual((base / "_process").resolve(), workspace_process.find_shared(project))
            (base / "a" / "_process" / "tools").mkdir(parents=True)
            self.assertEqual((base / "a" / "_process").resolve(), workspace_process.find_shared(project))
            # A project's own _process/ is not a parent's.
            (project / "_process" / "tools").mkdir(parents=True)
            self.assertEqual((base / "a" / "_process").resolve(), workspace_process.find_shared(project))


class Describe(unittest.TestCase):
    def test_reads_the_source_line_under_either_repository_name(self):
        with tempfile.TemporaryDirectory() as temp:
            process = Path(temp)
            record = process / workspace_process.VERSION_FILE
            for name in ["topic-reference-kit", "content-publishing-templates"]:
                record.write_text(f"Shared templates\nSource: {name} v0.29.0 (504e5e5)\n", encoding="utf-8")
                self.assertEqual("v0.29.0 (504e5e5)", workspace_process.describe(process))


class SkeletonScripts(unittest.TestCase):
    def test_skeleton_scripts_find_the_shared_templates(self):
        for path in [SKELETON / "project" / "build.ps1", SKELETON / "project" / "validate.ps1",
                     SKELETON / "optional" / "presentation" / "build-presentation.ps1",
                     SKELETON / "optional" / "presentation" / "setup-presentation.ps1"]:
            script = text(path)
            self.assertIn(workspace_process.RESOLVE_BLOCK, script, path.name)
            self.assertNotIn(".\\process\\", script, path.name)
            self.assertIsNone(workspace_process.convert_script(script, path.name), path.name)
        build = text(SKELETON / "project" / "build.ps1")
        self.assertIn('"$process/tools/build_folder.py" start', build)
        self.assertIn('"$process/tools/build_folder.py" finish', build)
        self.assertNotIn("$quarto", build)
        self.assertNotIn(".\\output\\", build)
        self.assertNotIn("process/", text(SKELETON / "project" / "_quarto.yml"))

    def test_convert_old_scripts(self):
        build = workspace_process.convert_script(OLD_BUILD.replace("\n", "\r\n"), "build.ps1")
        self.assertIn("\r\n", build)
        build = build.replace("\r\n", "\n")
        self.assertIn(workspace_process.RESOLVE_BLOCK, build)
        self.assertLess(build.index(workspace_process.PROFILE_BLOCK), build.index("$quarto = Get-Command"))
        self.assertIn('Test-Path "$process/templates/word/aira-reference-document.docx")) {', build)
        self.assertIn("missing from $process/.", build)
        self.assertIn('& $python.Source "$process/tools/build_core_markdown.py" --assembly', build)
        # Not the v0.23.0 skeleton's, so it is not upgraded further.
        self.assertIsNone(workspace_process.convert_script(build, "build.ps1", V0_23_BUILD or "x"))

        deck = workspace_process.convert_script(OLD_PRESENTATION, "build-presentation.ps1")
        self.assertIn('--template "$process/templates/powerpoint/AIRA Rapid Presentation Template.pptx" `', deck)
        self.assertIn("--output '.\\output\\sample-review.pptx'", deck)
        self.assertNotIn(workspace_process.PROFILE_BLOCK, deck)

    @unittest.skipUnless(V0_23_BUILD, "needs the v0.23.0 tag")
    def test_upgrade_v0_23_build(self):
        old = fill(V0_23_BUILD)
        self.assertIn("$quarto.Source render -M", old)
        upgraded = workspace_process.convert_script(old.replace("\n", "\r\n"), "build.ps1", V0_23_BUILD)
        self.assertEqual(fill(text(SKELETON / "project" / "build.ps1")).replace("\n", "\r\n"), upgraded)
        self.assertIsNone(workspace_process.convert_script(upgraded, "build.ps1", V0_23_BUILD))
        # A build.ps1 changed by its authors is left for them.
        changed = old.replace("$python = Get-Command", "Write-Host 'Building'\n$python = Get-Command")
        self.assertIsNone(workspace_process.upgrade_build(changed, V0_23_BUILD))

    def test_convert_quarto(self):
        converted = workspace_process.convert_quarto(OLD_QUARTO)
        self.assertEqual("format:\n  docx:\n    toc: true\n  html:\n    toc: true\n", converted)
        self.assertIsNone(workspace_process.convert_quarto(converted))
        self.assertIn("docx: default", workspace_process.convert_quarto(OLD_QUARTO.replace("    toc: true\n    ref", "    ref")))


class UpdateInPlace(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.source, self.target = base / "new", base / "_process"
        (self.source / "tools").mkdir(parents=True)
        (self.source / "tools" / "kept.py").write_text("new", encoding="utf-8")
        (self.source / "tools" / "added.py").write_text("added", encoding="utf-8")
        (self.target / "tools").mkdir(parents=True)
        (self.target / "old" / "deep").mkdir(parents=True)
        (self.target / "tools" / "kept.py").write_text("old", encoding="utf-8")
        # As git archive does, each copy's files carry their commit's time.
        os.utime(self.target / "tools" / "kept.py", (1_700_000_000, 1_700_000_000))
        (self.target / "tools" / "gone.py").write_text("gone", encoding="utf-8")
        (self.target / "old" / "deep" / "file.txt").write_text("gone", encoding="utf-8")
        (self.target / workspace_process.VERSION_FILE).write_text("old version", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_updates_files_and_removes_the_rest(self):
        workspace_process.update_in_place(self.source, self.target)
        self.assertEqual("new", (self.target / "tools" / "kept.py").read_text(encoding="utf-8"))
        self.assertEqual("added", (self.target / "tools" / "added.py").read_text(encoding="utf-8"))
        self.assertFalse((self.target / "tools" / "gone.py").exists())
        self.assertFalse((self.target / "old").exists())
        # The version record is the installer's to rewrite, last.
        self.assertEqual("old version", (self.target / workspace_process.VERSION_FILE).read_text(encoding="utf-8"))

    def test_waits_out_a_locked_file(self):
        real_copy, calls = workspace_process.shutil.copy2, []

        def locked_once(source, destination):
            calls.append(destination)
            if len(calls) == 1:
                raise PermissionError("locked")
            return real_copy(source, destination)

        with mock.patch.object(workspace_process, "LOCKED_WAIT", 0), \
                mock.patch.object(workspace_process.shutil, "copy2", locked_once):
            workspace_process.update_in_place(self.source, self.target)
        self.assertEqual("new", (self.target / "tools" / "kept.py").read_text(encoding="utf-8"))

    def test_stops_with_advice_when_a_file_stays_locked(self):
        def always_locked(source, destination):
            raise PermissionError("locked")

        with mock.patch.object(workspace_process, "LOCKED_WAIT", 0), \
                mock.patch.object(workspace_process.shutil, "copy2", always_locked):
            with self.assertRaises(SystemExit) as stopped:
                workspace_process.update_in_place(self.source, self.target)
        self.assertIn("run this again", str(stopped.exception))
        # Nothing was removed before the copying finished.
        self.assertTrue((self.target / "tools" / "gone.py").is_file())

    def test_remove_tree(self):
        workspace_process.remove_tree(self.target)
        self.assertFalse(self.target.exists())


class SharedCopies(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_shared_install_and_refresh(self):
        result = run(str(TOOL), str(self.base), "--shared", "--ref", "HEAD")
        self.assertEqual(0, result.returncode, result.stderr)
        shared = self.base / "_process"
        self.assertTrue((shared / "tools" / "build_guide.py").is_file())
        self.assertIn("Commit: ", (shared / "PROCESS-VERSION.txt").read_text(encoding="utf-8"))
        result = run(str(TOOL), str(self.base), "--shared", "--ref", "HEAD")
        self.assertEqual(0, result.returncode, result.stderr)

    def test_shared_install_is_conservative(self):
        (self.base / "_process").mkdir()
        result = run(str(TOOL), str(self.base), "--shared", "--ref", "HEAD")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("not installed by this tool", result.stderr)
        project = self.base / "project"
        project.mkdir()
        (project / "guide.json").write_text("{}\n", encoding="utf-8")
        result = run(str(TOOL), str(project), "--shared", "--ref", "HEAD")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("is a Topic Reference", result.stderr)

    def create(self, target: Path, *extra: str) -> subprocess.CompletedProcess:
        return run(str(NEW), str(target), "--stage", "workspace", "--title", "Sample Idea",
                   "--location", "Team Dropbox/Ideas", "--process-ref", "HEAD", *extra)

    def test_projects_share_one_copy(self):
        group = self.base.resolve() / "group"
        first = self.create(group / "idea-a", "--shared-process")
        self.assertEqual(0, first.returncode, first.stderr)
        self.assertIn("Installed the shared templates", first.stdout)
        second = self.create(group / "idea-b", "--shared-process")
        self.assertEqual(0, second.returncode, second.stderr)
        self.assertNotIn("Installed", second.stdout)
        self.assertIn(str(group / "_process"), second.stdout)
        self.assertTrue((group / "_process" / "PROCESS-VERSION.txt").is_file())
        for name in ["idea-a", "idea-b"]:
            self.assertFalse((group / name / "process").exists())
        # Refreshing a project that uses the shared copy points to --shared.
        refresh = run(str(TOOL), str(group / "idea-a"), "--ref", "HEAD")
        self.assertNotEqual(0, refresh.returncode)
        self.assertIn("--shared", refresh.stderr)

    def test_shared_process_is_only_for_workspaces(self):
        result = run(str(NEW), str(self.base / "standing"), "--visibility", "public", "--title", "Sample",
                     "--topic", "7", "--topic-name", "Sample", "--no-git", "--shared-process")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("submodule", result.stderr)

    def test_use_shared(self):
        group = self.base / "group"
        project = group / "idea"
        self.assertEqual(0, self.create(project).returncode)
        (project / "build.ps1").write_text(OLD_BUILD, encoding="utf-8")
        (project / "build-presentation.ps1").write_text(OLD_PRESENTATION, encoding="utf-8")
        (project / "_quarto.yml").write_text(OLD_QUARTO, encoding="utf-8")

        missing = run(str(TOOL), str(project), "--use-shared")
        self.assertNotEqual(0, missing.returncode)
        self.assertIn("--shared", missing.stderr)
        self.assertEqual(OLD_BUILD, (project / "build.ps1").read_text(encoding="utf-8"))

        self.assertEqual(0, run(str(TOOL), str(group), "--shared", "--ref", "HEAD").returncode)
        result = run(str(TOOL), str(project), "--use-shared")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Removed the project's own process/", result.stdout)
        self.assertFalse((project / "process").exists())
        self.assertIn(workspace_process.PROFILE_BLOCK, text(project / "build.ps1"))
        self.assertIn("still builds in the project", result.stdout)
        self.assertIn(workspace_process.RESOLVE_BLOCK, text(project / "validate.ps1"))
        self.assertIn('"$process/tools/build_rapid_presentation.py"', text(project / "build-presentation.ps1"))
        self.assertNotIn("process/", text(project / "_quarto.yml"))

        again = run(str(TOOL), str(project), "--use-shared")
        self.assertEqual(0, again.returncode, again.stderr)
        self.assertIn("Nothing to change", again.stdout)

    @unittest.skipUnless(V0_23_BUILD, "needs the v0.23.0 tag")
    def test_update_build(self):
        project = self.base / "idea"
        self.assertEqual(0, self.create(project).returncode)
        build = project / "build.ps1"
        current = text(build)
        filled = workspace_process.skeleton_pattern(text(SKELETON / "project" / "build.ps1")).fullmatch(current)
        old = (V0_23_BUILD.replace("\r\n", "\n").replace("{{ASSEMBLY}}", filled["assembly"])
               .replace("{{BUILD_MESSAGE}}", filled["message"]))
        build.write_bytes(old.replace("\n", "\r\n").encode("utf-8"))
        result = run(str(TOOL), str(project), "--update-build")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Replaced build.ps1", result.stdout)
        self.assertEqual(current.replace("\n", "\r\n").encode("utf-8"), build.read_bytes())
        self.assertTrue((project / "process").is_dir())
        again = run(str(TOOL), str(project), "--update-build")
        self.assertEqual(0, again.returncode, again.stderr)
        self.assertIn("Nothing to change", again.stdout)
        # A build.ps1 its authors changed is left as it is.
        changed = old.replace("$python = Get-Command", "Write-Host 'Building'\n$python = Get-Command")
        build.write_text(changed, encoding="utf-8", newline="\n")
        refused = run(str(TOOL), str(project), "--update-build")
        self.assertNotEqual(0, refused.returncode)
        self.assertIn("Edit it by hand", refused.stderr)
        self.assertEqual(changed, text(build))

    def test_use_shared_keeps_a_process_folder_it_did_not_install(self):
        group = self.base / "group"
        project = group / "idea"
        self.assertEqual(0, self.create(project, "--no-git").returncode)
        (project / "process" / "tools").mkdir(parents=True)
        self.assertEqual(0, run(str(TOOL), str(group), "--shared", "--ref", "HEAD").returncode)
        result = run(str(TOOL), str(project), "--use-shared")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Kept process/", result.stdout)
        self.assertTrue((project / "process").is_dir())


if __name__ == "__main__":
    unittest.main()
