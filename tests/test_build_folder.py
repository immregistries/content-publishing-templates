"""Tests for tools/build_folder.py: building outside the project and copying output/ back."""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_folder.py"
sys.path.insert(0, str(ROOT / "tools"))
import build_folder  # noqa: E402

# A stand-in for quarto: records its arguments, folder, and profile, and writes
# output/ as quarto render would, leaving <Name>_files/ beside the source.
FAKE_QUARTO = textwrap.dedent("""\
    import json, os, sys
    from pathlib import Path
    here = Path.cwd()
    (here / "Example_files" / "libs").mkdir(parents=True, exist_ok=True)
    (here / "output").mkdir(exist_ok=True)
    (here / "output" / "Example.docx").write_text("docx", encoding="utf-8")
    (here / "seen.json").write_text(json.dumps({
        "args": sys.argv[1:], "cwd": str(here), "profile": os.environ.get("QUARTO_PROFILE"),
        "content": sorted(p.name for p in (here / "content").iterdir()),
    }), encoding="utf-8")
    sys.exit(int(os.environ.get("FAKE_QUARTO_EXIT", "0")))
""")


class BuildFolder(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = self.base = Path(self.temp.name).resolve()
        self.process = base / "_process"
        (self.process / "templates" / "word").mkdir(parents=True)
        (self.process / "templates" / "word" / "aira-reference-document.docx").write_bytes(b"docx")
        self.project = base / "group" / "project"
        for folder in ["content", "output/guide", ".quarto", "Example_files", "sources/private", "private"]:
            (self.project / folder).mkdir(parents=True)
        (self.project / "_quarto.yml").write_text("project:\n  output-dir: output\n", encoding="utf-8")
        (self.project / "Example.qmd").write_text("---\ntitle: Example\n---\n", encoding="utf-8")
        (self.project / "content" / "01-intro.md").write_text("# Intro\n", encoding="utf-8")
        (self.project / "output" / "old-only.txt").write_text("kept", encoding="utf-8")
        (self.project / "sources" / "notes.md").write_text("notes", encoding="utf-8")
        (self.project / "sources" / "private" / "secret.txt").write_text("x", encoding="utf-8")
        (self.project / "_quarto-process.yml").write_text(build_folder.PROFILE_HEADER + "\n", encoding="utf-8")
        bin_dir = base / "bin"
        bin_dir.mkdir()
        (bin_dir / "fake_quarto.py").write_text(FAKE_QUARTO, encoding="utf-8")
        if os.name == "nt":
            (bin_dir / "quarto.cmd").write_text(f'@"{sys.executable}" "%~dp0fake_quarto.py" %*\r\n', encoding="utf-8")
        else:
            launcher = bin_dir / "quarto"
            launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fake_quarto.py" "$@"\n')
            launcher.chmod(0o755)
        self.env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
                        TR_BUILD_DIR=str(base / "builds"))
        with mock.patch.dict(os.environ, {"TR_BUILD_DIR": str(base / "builds")}):
            self.build = build_folder.build_folder(self.project)

    def tearDown(self):
        self.temp.cleanup()

    def step(self, *args: str, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(TOOL), *args], cwd=self.project,
                              env=dict(self.env, **env), capture_output=True, text=True)

    def full_build(self, *render_args: str) -> None:
        started = self.step("start")
        self.assertEqual(0, started.returncode, started.stderr)
        self.assertEqual(self.build.as_posix(), started.stdout.strip())
        # A later step writes into the build folder's output/, as build.ps1's do.
        (self.build / "output" / "guide").mkdir()
        (self.build / "output" / "guide" / "index.html").write_text("guide", encoding="utf-8")
        rendered = self.step("render", "--process", "../../_process", *render_args)
        self.assertEqual(0, rendered.returncode, rendered.stdout + rendered.stderr)
        finished = self.step("finish")
        self.assertEqual(0, finished.returncode, finished.stderr)

    def seen(self) -> dict:
        return json.loads((self.build / "seen.json").read_text(encoding="utf-8"))

    def test_builds_outside_and_copies_output_back(self):
        self.full_build("-M", "change-version:v1.0.0")
        self.assertEqual(["render", "-M", "change-version:v1.0.0"], self.seen()["args"])
        self.assertEqual(str(self.build), self.seen()["cwd"])
        self.assertEqual("process", self.seen()["profile"])
        self.assertEqual(["01-intro.md"], self.seen()["content"])
        output = self.project / "output"
        self.assertEqual("docx", (output / "Example.docx").read_text(encoding="utf-8"))
        self.assertEqual("guide", (output / "guide" / "index.html").read_text(encoding="utf-8"))
        self.assertEqual("kept", (output / "old-only.txt").read_text(encoding="utf-8"))
        # Nothing else in the project changes, and Quarto's working folder stays outside.
        self.assertFalse((self.project / "seen.json").exists())
        self.assertEqual([], list((self.project / "Example_files").iterdir()))
        # The profile names the shared templates by absolute path, in the build folder only.
        profile = (self.build / "_quarto-process.yml").read_text(encoding="utf-8")
        self.assertIn(f"reference-doc: {self.process.as_posix()}/templates/word/aira-reference-document.docx", profile)
        self.assertIn(f"- {self.process.as_posix()}/templates/word/topic-reference.lua", profile)
        self.assertFalse((self.project / "_quarto-process.yml").exists())
        for path in ["sources/private", "private", "output/old-only.txt", ".quarto"]:
            self.assertFalse((self.build / path).exists(), path)
        self.assertTrue((self.build / "sources" / "notes.md").is_file())

    def test_second_build_follows_the_project(self):
        self.full_build()
        (self.build / ".quarto").mkdir()
        (self.build / ".quarto" / "cache.txt").write_text("kept", encoding="utf-8")
        (self.project / "content" / "01-intro.md").unlink()
        (self.project / "content" / "02-next.md").write_text("# Next\n", encoding="utf-8")
        self.full_build()
        self.assertEqual(["02-next.md"], self.seen()["content"])
        self.assertEqual("kept", (self.build / ".quarto" / "cache.txt").read_text(encoding="utf-8"))

    def test_start_clears_the_previous_output(self):
        self.full_build()
        self.assertEqual(0, self.step("start").returncode)
        self.assertEqual([], list((self.build / "output").iterdir()))

    def test_render_needs_start(self):
        result = self.step("render", "--process", "../../_process")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("start first", result.stderr)

    def test_failed_render_reports_its_exit_code(self):
        self.assertEqual(0, self.step("start").returncode)
        self.assertEqual(3, self.step("render", "--process", "../../_process", FAKE_QUARTO_EXIT="3").returncode)

    def test_refuses_quarto_yml_naming_the_templates(self):
        (self.project / "_quarto.yml").write_text(
            "format:\n  docx:\n    reference-doc: process/templates/word/aira-reference-document.docx\n",
            encoding="utf-8")
        self.assertEqual(0, self.step("start").returncode)
        result = self.step("render", "--process", "../../_process")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("still names the shared Word templates", result.stderr)

    def test_only_render_passes_arguments_on(self):
        result = self.step("start", "-M", "x")
        self.assertNotEqual(0, result.returncode)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_build_folders_differ_by_project(self):
        other = self.base / "elsewhere" / "project"
        with mock.patch.dict(os.environ, {"TR_BUILD_DIR": ""}):
            first, second = build_folder.build_folder(self.project), build_folder.build_folder(other)
        self.assertNotEqual(first, second)
        self.assertEqual((Path(tempfile.gettempdir()) / "tr-build").resolve(), first.parent)
        self.assertTrue(first.name.startswith("project-"))

    def test_retry_waits_out_a_lock(self):
        calls = []

        def locked_twice():
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError("locked")
            return "done"

        def always_locked():
            raise PermissionError("locked")

        with mock.patch.object(build_folder, "LOCKED_WAIT", 0):
            self.assertEqual("done", build_folder.retry(locked_twice, "Copying"))
            with self.assertRaises(SystemExit):
                build_folder.retry(always_locked, "Copying")


if __name__ == "__main__":
    unittest.main()
