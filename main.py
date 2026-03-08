"""
Entry point and file-level orchestration for the PokerStars-to-H2N converter.

This module:
    - reads all files from SOURCE_DIR (see config.py)
    - splits each file into individual hands
    - converts each hand using Hand
    - writes corresponding '* converted.txt' files to TARGET_DIR
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from config import SOURCE_DIR, TARGET_DIR
from hand import Hand
import logger


def get_hands(text: str) -> List[Hand]:
    """
    Split a raw text file into individual Hand objects.

    Uses "PokerStars Hand" as a delimiter, handling a possible empty
    first part and incrementing error_hands_count when needed.
    """
    delimiter = "PokerStars Hand"
    parts = text.split(delimiter)

    if parts and not parts[0]:
        parts = parts[1:]

    hands: List[Hand] = []

    for part in parts:
        stripped = part.strip()
        if not stripped:
            continue
        hands.append(Hand(delimiter + part))

    if parts and not parts[0].strip().startswith("PokerStars"):
        Hand.error_hands_count += 1

    return hands


def read_file(path: Path) -> str:
    """
    Read the entire content of a file as a single string.

    Reads all lines, logs success or critical error, and joins lines with '\n'.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
        logger.log(0, f"File {path} read success")
        return text.replace("\r\n", "\n")
    except Exception as exc:  # noqa: BLE001
        logger.log(2, f"Read {path} failed\n{exc}")
        return ""


def write_file(path: Path, value: str) -> None:
    """
    Write a string to the given path, logging success or failure.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        logger.log(0, f"File {path} write success")
    except Exception as exc:  # noqa: BLE001
        logger.log(2, f"Write {path} failed\n{exc}")


def main(argv: list[str] | None = None) -> None:
    """
    Main entry function.

    Behavior:
        - If no arguments are provided, prints usage.
        - Otherwise, uses SOURCE_DIR and TARGET_DIR from config.py.
        - Iterates over all files in SOURCE_DIR and writes converted files
          to TARGET_DIR with ' converted.txt' suffix.
    """
    if argv is None:
        argv = sys.argv[1:]

    if not argv:
        print("Usage: python main.py [any-arg-to-run]")
        return

    source_dir = SOURCE_DIR
    target_dir = TARGET_DIR

    if not source_dir.is_dir():
        logger.log(2, f"Source directory does not exist: {source_dir}")
        return

    for file_path in source_dir.iterdir():
        if not file_path.is_file():
            continue

        output_file = target_dir / f"{file_path.name} converted.txt"

        text = read_file(file_path)
        if not text:
            continue

        hands = get_hands(text)

        pieces = [hand.history + "\n\n" for hand in hands]
        write_file(output_file, "".join(pieces))


if __name__ == "__main__":
    main()
