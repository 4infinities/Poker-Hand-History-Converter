# PokerStars Hand Converter

This project converts Smarthand-style WPN hand history (PokerStars format) files from a source directory
into a format compatible with Hand2Note, writing one converted file per input.

The logic includes:
- BombPot detection and rake cap handling
- Run It Twice turn/river and showdown processing
- Header and text normalization rules

## Project structure

| File       | Role / Notes |
|-----------|--------------|
| `config.py` | Holds `SOURCE_DIR` and `TARGET_DIR` paths. Edit these to match your environment. |
| `logger.py` | Simple logger with levels 0 (info), 1 (error), 2 (critical), plus `critical_errors.log` file. |
| `hand.py` | `Hand` class that parses a single raw hand text and builds the final converted string. |
| `main.py` | Entry point. Reads all files from `SOURCE_DIR` and writes converted files to `TARGET_DIR`. |

You can extend this table with more details as you go.

## Usage

1. Install Python 3.11 or newer.
2. Copy this folder somewhere on your machine.
3. Edit `config.py` and set:
   - `SOURCE_DIR` to the directory containing your raw PokerStars hand history files.
   - `TARGET_DIR` to the directory where you want converted files to be written.
4. Open a terminal in this folder and run:

```bash
python main.py run
