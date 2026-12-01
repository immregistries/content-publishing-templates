"""The content check's warning for long tables without row anchors."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_content  # noqa: E402


def table(rows: int) -> str:
    body = "".join(f"| T-{number:02d} | Task {number} |\n" for number in range(1, rows + 1))
    return "| ID | Task |\n|---|---|\n" + body


class LongTables(unittest.TestCase):
    def found(self, text):
        return check_content.long_tables_without_row_anchors(text)

    def test_a_long_table_without_row_anchors_is_found(self):
        self.assertEqual([(3, 9)], self.found("# A\n\n" + table(9)))

    def test_eight_rows_or_fewer_are_not_found(self):
        self.assertEqual([], self.found(table(8)))

    def test_row_anchors_before_the_table_count(self):
        self.assertEqual([], self.found("<!-- row-anchors -->\n\n" + table(12)))
        self.assertEqual([], self.found(
            "<!-- row-anchors -->\n<!-- changed v0.5.0 rows=T-01:\n  Note. -->\n\n" + table(12)))

    def test_row_anchors_apply_only_to_the_next_table(self):
        text = "<!-- row-anchors -->\n\n" + table(9) + "\nText.\n\n" + table(10)
        self.assertEqual([(17, 10)], self.found(text))

    def test_tables_in_fences_are_ignored(self):
        self.assertEqual([], self.found("```\n" + table(10) + "```\n"))


if __name__ == "__main__":
    unittest.main()
