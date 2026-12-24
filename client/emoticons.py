"""Load and recognize classic messenger emoticons."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
EMOTICON_DIR = ROOT_DIR / "data" / "emoticons" / "yahoo"


@dataclass(frozen=True)
class Emoticon:
    """Represent a graphical emoticon and its shortcut."""

    name: str
    label: str
    shortcut: str
    path: Path


def load_emoticons(
    root: Path = EMOTICON_DIR,
) -> tuple[Emoticon, ...]:
    """Load available emoticons from a local catalog."""
    manifest = root / "emoticons.json"

    try:
        records = json.loads(
            manifest.read_text(encoding="utf-8"),
        )
    except (OSError, ValueError):
        return ()

    if not isinstance(records, list):
        return ()

    emoticons: list[Emoticon] = []

    for record in records:
        if not isinstance(record, dict):
            continue

        name = record.get("name")
        label = record.get("label")
        shortcut = record.get("shortcut")

        if not (
            isinstance(name, str)
            and name.isascii()
            and name.isalnum()
            and isinstance(label, str)
            and isinstance(shortcut, str)
            and shortcut
        ):
            continue

        path = root / f"{name}.gif"

        if path.is_file():
            emoticons.append(
                Emoticon(name, label, shortcut, path),
            )

    return tuple(emoticons)


def split_emoticons(
    text: str,
    emoticons: tuple[Emoticon, ...],
) -> list[str | Emoticon]:
    """Separate plain text and recognized emoticon shortcuts."""
    if not emoticons:
        return [text]

    lookup = {
        item.shortcut.lower(): item
        for item in emoticons
    }

    shortcuts = sorted(
        lookup, key=len, reverse=True,
    )

    pattern = re.compile(
        "|".join(re.escape(code) for code in shortcuts),
        re.IGNORECASE | re.ASCII,
    )

    parts: list[str | Emoticon] = []
    position = 0

    for match in pattern.finditer(text):
        if match.start() > position:
            parts.append(text[position:match.start()])

        parts.append(lookup[match.group().lower()])
        position = match.end()

    if position < len(text):
        parts.append(text[position:])

    return parts
