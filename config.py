"""
Configuration module for the PokerStars-to-H2N converter.

Edit SOURCE_DIR and TARGET_DIR to point to your local folders.
"""

from pathlib import Path

# Folder with raw PokerStars hand history files
SOURCE_DIR: Path = Path(r"F:\WPN 1k+\test")

# Folder where converted files will be written
TARGET_DIR: Path = Path(r"F:\WPN 1k+\Output")
