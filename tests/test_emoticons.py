"""Test classic emoticon loading and shortcut recognition."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from client.emoticons import load_emoticons, split_emoticons


class EmoticonTests(unittest.TestCase):
    """Verify emoticon catalog loading and text parsing."""

    def setUp(self) -> None:
        """Create an isolated emoticon catalog."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        records = [
            {
                "name": "happy",
                "label": "Happy",
                "shortcut": ":)",
            },
            {
                "name": "laughing",
                "label": "Laughing",
                "shortcut": ":))",
            },
            {
                "name": "grin",
                "label": "Big grin",
                "shortcut": ":D",
            },
        ]

        for record in records:
            name = record["name"]
            (self.root / f"{name}.gif").touch()

        (self.root / "emoticons.json").write_text(
            json.dumps(records),
            encoding="utf-8",
        )

        self.emoticons = load_emoticons(self.root)

    def test_load_catalog(self) -> None:
        """Load all available emoticon definitions."""
        self.assertEqual(len(self.emoticons), 3)

    def test_missing_catalog(self) -> None:
        """Allow normal messages without an installed pack."""
        self.assertEqual(
            load_emoticons(self.root / "missing"),
            (),
        )

    def test_missing_image(self) -> None:
        """Skip emoticons whose image files are missing."""
        (self.root / "happy.gif").unlink()

        self.assertEqual(
            len(load_emoticons(self.root)),
            2,
        )

    def test_plain_text(self) -> None:
        """Preserve text and modern Unicode emojis."""
        text = "Hello, stranger! 😊"

        self.assertEqual(
            split_emoticons(text, self.emoticons),
            [text],
        )

    def test_multiple_emoticons(self) -> None:
        """Recognize multiple shortcuts in a single message."""
        parts = split_emoticons(
            "Hello :) :D", self.emoticons,
        )

        self.assertEqual(parts, [
            "Hello ",
            self.emoticons[0],
            " ",
            self.emoticons[2],
        ])

    def test_longest_shortcut(self) -> None:
        """Prefer the longest matching emoticon shortcut."""
        self.assertEqual(
            split_emoticons(":))", self.emoticons),
            [self.emoticons[1]],
        )

    def test_case_insensitive(self) -> None:
        """Recognize uppercase and lowercase shortcuts."""
        self.assertEqual(
            split_emoticons(":d", self.emoticons),
            [self.emoticons[2]],
        )
