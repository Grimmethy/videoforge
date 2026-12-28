"""Tests for Docs/LICENSE-REVIEW-wangp.md (the WanGP license review, file LICENSE-REVIEW-wangp.md).

Read-only: checks the title, status line, required headings (each exactly once) and the Gate wording
that blocks WanGP or HY-WORLD code reuse. No network, no live system.
"""
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "Docs", "LICENSE-REVIEW-wangp.md")

TITLE = "# WanGP license review"
STATUS = "Status: open"
REQUIRED_HEADINGS = ["## Open question", "## Candidates", "## Compatibility", "## Repo facts", "## Human decisions", "## Gate"]
GATE_TEXT = "No WanGP or HY-WORLD code reuse may happen until"


class LicenseReviewWangpTest(unittest.TestCase):
    def read_doc(self):
        with open(DOC, encoding="utf-8") as f:
            return f.read()

    def test_title_is_on_line_one_and_status_is_open(self):
        text = self.read_doc()
        lines = text.splitlines()
        self.assertTrue(lines and lines[0] == TITLE, "line 1 of the doc must be %r" % TITLE)
        self.assertIn(STATUS, text, "the doc must carry the status line %r" % STATUS)

    def test_each_required_heading_appears_exactly_once(self):
        lines = self.read_doc().splitlines()
        for heading in REQUIRED_HEADINGS:
            count = sum(1 for line in lines if line.strip() == heading)
            self.assertEqual(count, 1, "heading %r must appear exactly once, found %d" % (heading, count))

    def test_gate_section_still_blocks_reuse(self):
        self.assertIn(GATE_TEXT, self.read_doc(), "the Gate section must still block WanGP or HY-WORLD code reuse")


if __name__ == "__main__":
    unittest.main()
