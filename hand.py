"""
Hand parsing and formatting logic.

This module contains the Hand class, which takes a single raw PokerStars
hand history text block and converts it into a Hand2Note-compatible format.

The implementation includes:
    - splitting street-by-street sections
    - BombPot detection and pot/rake computation
    - Run It Twice handling (turn/river and showdowns)
    - header and text normalization using string replacement maps
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from math import inf
from typing import Dict, List


@dataclass
class Hand:
    """
    Representation of a single PokerStars hand and its converted history.

    Attributes:
        raw_history: Original raw text for this hand (as extracted from file).
        history: Final converted string ready to be written to the output file.
    """

    raw_history: str
    history: str = ""

    _header: str = ""
    _preflop: str = ""
    _flop: str = ""
    _turn: str = ""
    _river: str = ""
    _showdown: str = ""
    _summary: str = ""
    _runs_and_showdowns: str = ""

    _is_bomb: bool = False
    _run_it_twice_turn: bool = False
    _run_it_twice_river: bool = False

    _rake_cap: float = 3.0

    hands_count: int = 0
    error_hands_count: int = 0

    _alliners: List[int] = field(default_factory=lambda: [-1] * 9)
    _bets: List[float] = field(default_factory=lambda: [0.0] * 9)

    def __post_init__(self) -> None:
        """
        Post-init hook to perform the full parsing and formatting pipeline.
        """
        type(self).hands_count += 1
        self._split_history()
        self._format_history()

    # -------------------------------------------------------------------------
    # High-level pipeline
    # -------------------------------------------------------------------------

    def _split_history(self) -> None:
        """
        Split the raw history into header, preflop, flop, turn, river, showdown, and summary.
        """
        lines = re.split(r"\r\n|\n", self.raw_history)
        i = 0

        raise_pattern = re.compile(r"(.+?: raises \$)(\d+\.\d{2})( to \$)(\d+\.\d{2})")

        def process_block(index: int, end_marker: str) -> tuple[str, int]:
            """
            Collect lines up to (but not including) a line containing end_marker.

            Special case:
                - If a line contains "raises", apply a regex substitution to
                  adjust the formatting of raise sizes.
            """
            block_lines: List[str] = []
            while index < len(lines) and end_marker not in lines[index]:
                line = lines[index]
                if "raises" in line:

                    def repl(m: re.Match) -> str:
                        return f"{m.group(1)}{m.group(4)}{m.group(3)}{m.group(4)}"

                    line = raise_pattern.sub(repl, line)
                block_lines.append(line)
                index += 1
            return ("\n".join(block_lines) + "\n") if block_lines else "", index

        self._header, i = process_block(i, "*** HOLE CARDS ***")

        if "*** FLOP ***" in self.raw_history:
            self._preflop, i = process_block(i, "*** FLOP ***")

        if "*** TURN ***" in self.raw_history:
            self._flop, i = process_block(i, "*** TURN ***")

        if "*** RIVER ***" in self.raw_history:
            self._turn, i = process_block(i, "*** RIVER ***")

        if "*** FIRST TURN ***" in self.raw_history:
            self._flop, i = process_block(i, "*** FIRST TURN ***")
            self._run_it_twice_turn = True

        if "*** FIRST RIVER ***" in self.raw_history and not self._run_it_twice_turn:
            self._turn, i = process_block(i, "*** FIRST RIVER ***")
            self._run_it_twice_river = True

        if "*** SHOW DOWN ***" in self.raw_history:
            self._river, i = process_block(i, "*** SHOW DOWN ***")

        if self._river and len(self._river) > 1:
            if "*** SUMMARY ***" in self.raw_history:
                self._showdown, i = process_block(i, "*** SUMMARY ***")
        elif not self._run_it_twice_river and not self._run_it_twice_turn:
            self._river, i = process_block(i, "*** SUMMARY ***")
        elif self._run_it_twice_turn or self._run_it_twice_river:
            self._runs_and_showdowns, i = process_block(i, "*** SUMMARY ***")

        if i < len(lines):
            summary_lines = lines[i:]
            self._summary = "\n".join(summary_lines) + "\n"
        else:
            self._summary = ""

        self._is_bomb = "posts the ante" in self._header

    def _format_history(self) -> None:
        """
        Apply all formatting transformations and pot/rake calculations.
        """
        self._header = self._format_header(self._header)

        self._preflop = self._replace_common_symbols(self._preflop)
        self._flop = self._replace_common_symbols(self._flop)
        if not self._run_it_twice_turn:
            self._turn = self._replace_common_symbols(self._turn)
        if not self._run_it_twice_river and not self._run_it_twice_turn:
            self._river = self._replace_common_symbols(self._river)

        pot: float = 0.0
        players: int = 0

        if not self._is_bomb:
            return

        pot_ref = [pot]
        players_ref = [players]

        self._calculate_preflop_pot(self._header, pot_ref, players_ref)
        pot, players = pot_ref[0], players_ref[0]

        self._process_street(pot_ref, players_ref, "preflop", self._preflop)
        pot, players, self._preflop = pot_ref[0], players_ref[0], self._processed_text

        self._process_street(pot_ref, players_ref, "flop", self._flop)
        pot, players, self._flop = pot_ref[0], players_ref[0], self._processed_text

        self._process_street(pot_ref, players_ref, "turn", self._turn)
        pot, players, self._turn = pot_ref[0], players_ref[0], self._processed_text

        self._process_street(pot_ref, players_ref, "river", self._river)
        pot, players, self._river = pot_ref[0], players_ref[0], self._processed_text

        if self._showdown.strip():
            self._process_street(pot_ref, players_ref, "showdown", self._showdown)
            pot, players, self._showdown = pot_ref[0], players_ref[0], self._processed_text

        summary_replacements: Dict[str, str] = {
            "collected (": "did not show and won ",
            ")\r\n": "\n",
            "won (": "won ",
            "),": ",",
            "Hand was run twice\r\n": "",
            "FIRST Board": "Board 1",
            "SECOND Board": "Board 2",
        }
        self._summary = self._replace_all(self._summary, summary_replacements)

        rake = min(pot * 0.05, self._rake_cap)
        displayed_pot = pot - rake

        lines = [ln for ln in re.split(r"[\n\r]+", self._summary) if ln]
        rebuilt: List[str] = []

        for idx, line in enumerate(lines):
            if idx == 0:
                rebuilt.append(line)
            elif idx == 1:
                if self._is_bomb:
                    rebuilt.append("BombPot")
                if "Total pot" in line:
                    rak = min(pot * 0.05, self._rake_cap) if self._flop.strip() else 0.0
                    displayed_po = pot - rak
                    rebuilt.append(f"Total pot ${displayed_po:.2f} | Rake ${rak:.2f}")
            else:
                if "Board 2" in line:
                    continue
                if "," in line:
                    pattern = r"(.+? )(and .+?)(, .*)"

                    def repl(m: re.Match) -> str:
                        return f"{m.group(1)}{m.group(2)}"

                    rebuilt.append(re.sub(pattern, repl, line))
                else:
                    rebuilt.append(line)

        if self._runs_and_showdowns.strip():
            self._format_run_it_twice(pot, rake, self._runs_and_showdowns)
            for idx, line in enumerate(lines):
                if idx <= 2:
                    continue
                if "," in line:
                    pattern2 = r"(.+? )(and .+?)(, )(and .+?)"

                    def repl2(m: re.Match) -> str:
                        return f"{m.group(1)}{m.group(4)}"

                    rebuilt.append(re.sub(pattern2, repl2, line))
                else:
                    rebuilt.append(line)

        self._summary = "\n".join(rebuilt).strip()

        if self.history != "\n\n":
            self.history = (
                f"{self._header}"
                f"{self._preflop}"
                f"{self._flop}"
                f"{self._turn}"
                f"{self._river}"
                f"{self._showdown}"
                f"{self._runs_and_showdowns}"
                f"{self._summary}"
            )

    # -------------------------------------------------------------------------
    # Helper transformations
    # -------------------------------------------------------------------------

    @staticmethod
    def _replace_all(text: str, mapping: Dict[str, str]) -> str:
        """Apply a series of simple text replacements using str.replace."""
        for old, new in mapping.items():
            text = text.replace(old, new)
        return text

    def _format_header(self, header_text: str) -> str:
        """
        Normalize header text.

        Drops site prefix, converts game type framing, and normalizes table/chips wording.
        """
        replacements: Dict[str, str] = {
            "PokerStars ": "",
            ": Hold'em No Limit (": " - Holdem(No Limit) - ",
            " USD) ": " ",
            "Table '": "",
            "' ": " ",
            " in chips)": ")",
            "the ante": "ante",
            ": posts": " posts",
            "small blind": "the small blind",
            "big blind": "the big blind",
            "$5.00/$10.00": "$5.00/$10.00 ",
            "$10.00/$20.00": "$10.00/$20.00 ",
            "$15.00/$30.00": "$15.00/$30.00 ",
            "$25.00/$50.00": "$25.00/$50.00 ",
            "$50.00/$100.00": "$50.00/$100.00 ",
            "$100.00/$200.00": "$100.00/$200.00 ",
        }
        return self._replace_all(header_text, replacements)

    def _replace_common_symbols(self, text: str) -> str:
        """
        Replace common phrases in non-header streets.
        """
        replacements = {
            ": ": " ",
            "doesn't show hand": "does not show",
        }
        return self._replace_all(text, replacements)

    # -------------------------------------------------------------------------
    # Pot / rake calculations
    # -------------------------------------------------------------------------

    def _calculate_preflop_pot(self, street: str, pot_ref: List[float], players_ref: List[int]) -> None:
        """
        Parse the header/street to compute initial pot (antes) and player count.
        """
        regex = re.compile(r"posts .* \$([0-9]+\.[0-9]{2})")
        lines = [ln for ln in re.split(r"[\n\r]+", street) if ln]

        pot = pot_ref[0]
        players = players_ref[0]

        for line in lines:
            match = regex.search(line)
            if match:
                ante_value = float(match.group(1))
                pot += ante_value
            if "Seat " in line:
                players += 1

        players -= 1
        if players == 2:
            self._rake_cap = 1.25
        elif players == 3:
            self._rake_cap = 1.75
        elif players == 4:
            self._rake_cap = 2.25

        pot_ref[0] = pot
        players_ref[0] = players

    def _process_street(
        self,
        pot_ref: List[float],
        players_ref: List[int],
        street_name: str,
        text: str,
    ) -> None:
        """
        Process a single street: inject pot/rake line, then update pot.
        """
        if not text.strip():
            self._processed_text = text
            return

        lines = [ln for ln in re.split(r"[\n\r]+", text) if ln]
        updated_lines: List[str] = []

        markers = ("*** HOLE CARDS ***", "*** FLOP ***", "*** TURN ***", "*** RIVER ***")

        pot = pot_ref[0]
        players = players_ref[0]

        rake = min(pot * 0.05, self._rake_cap)
        displayed_pot = pot - rake
        formatted_displayed_pot = f"{displayed_pot:.2f}"
        formatted_rake = f"{rake:.2f}"

        found_marker = False

        for line in lines:
            contains_marker = False
            for marker in markers:
                if marker in line:
                    if marker == "*** HOLE CARDS ***":
                        displayed_pot = pot
                        rake = 0.0
                        formatted_displayed_pot = f"{displayed_pot:.2f}"
                        formatted_rake = f"{rake:.2f}"
                    contains_marker = True
                    updated_lines.append(line)
                    if self._is_bomb or street_name != "preflop":
                        updated_lines.append(f"Main pot ${formatted_displayed_pot} | Rake ${formatted_rake}")
                    found_marker = True
                    break

            if not contains_marker and ("collected" not in line or street_name == "summary"):
                updated_lines.append(line)

        if not found_marker:
            updated_lines.append(f"Main pot ${formatted_displayed_pot} | Rake ${formatted_rake}")

        self._processed_text = "\n".join(updated_lines) + "\n"

        self._calculate_pot(players_ref, pot_ref, lines)

    def _calculate_pot(self, players_ref: List[int], pot_ref: List[float], lines: List[str]) -> None:
        """
        Update the pot for a street based on raises, calls, bets, and uncalled amounts.
        """
        raise_re = re.compile(r"to \$([0-9]+\.[0-9]{2})")
        call_re = re.compile(r"s \$([0-9]+\.[0-9]{2})")
        uncall_re = re.compile(r"\$([0-9]+\.[0-9]{2})")

        players = players_ref[0]
        pot = pot_ref[0]

        raise_counter = 0
        active_players = 0

        self._alliners = [-1] * 9
        self._bets = [0.0] * 9

        for line in lines:
            if "Uncalled" in line:
                m = uncall_re.search(line)
                if m:
                    bet = float(m.group(1))
                    pot -= bet

            if "folds" in line:
                players -= 1
                if active_players > players:
                    active_players -= 1

            if "bets" in line:
                m = call_re.search(line)
                if "all-in" in line:
                    pass
                active_players += 1
                if m:
                    self._bets[0] = float(m.group(1))

            if "calls" in line:
                m = call_re.search(line)
                if m:
                    bet_amount = float(m.group(1))
                    if "all-in" in line:
                        pass
                    if active_players == players:
                        idx = self._smallest_index_finder(self._bets)
                        self._bets[idx] += bet_amount
                    else:
                        active_players += 1
                        self._bets[active_players - 1] = bet_amount

            if "raises" in line:
                raise_counter += 1
                m = raise_re.search(line)
                if m:
                    bet_amount = float(m.group(1))
                    if raise_counter == 1:
                        active_players += 1
                        self._bets[active_players - 1] = bet_amount
                    elif active_players == players:
                        idx = self._smallest_index_finder(self._bets)
                        self._bets[idx] = bet_amount
                    else:
                        active_players += 1
                        self._bets[active_players - 1] = bet_amount
                if "all-in" in line:
                    pass

        pot += sum(self._bets)

        players_ref[0] = players
        pot_ref[0] = pot

    # -------------------------------------------------------------------------
    # Run It Twice
    # -------------------------------------------------------------------------

    def _format_run_it_twice(self, pot: float, rake: float, street: str) -> None:
        """
        Rewrite Run It Twice sections, adjusting labels and inserting pot/rake lines.
        """
        replacements = {
            "FIRST RIVER": "RIVER 1",
            "SECOND RIVER": "RIVER 2",
            "FIRST SHOW DOWN": "SHOW DOWN 1",
            "SECOND SHOW DOWN": "SHOW DOWN 2",
            "from pot": "from main pot",
            "FIRST TURN": "TURN 1",
            "SECOND TURN": "TURN 2",
        }

        street = self._replace_all(street, replacements)
        lines = [ln for ln in re.split(r"[\n\r]+", street) if ln]

        updated_lines: List[str] = []
        second_round: List[str] = []

        updated_lines.append("*** RUN IT TWICE ***")

        pot_half = pot / 2.0
        rake_half = rake / 2.0
        formatted_pot = f"{pot_half:.2f}"
        formatted_rake = f"{rake_half:.2f}"
        showdown_number = 1

        for line in lines:
            if "collected" in line:
                updated_lines.append(f"{line} {showdown_number}")
                showdown_number += 1
            elif "TURN 2" in line or "RIVER 2" in line:
                second_round.append(line)
                second_round.append(f"Main pot ${formatted_pot} | Rake ${formatted_rake}")
            elif "SHOW DOWN 2" in line:
                updated_lines.append("\n".join(second_round).strip())
                updated_lines.append(line)
                updated_lines.append(f"Main pot ${formatted_pot} | Rake ${formatted_rake}")
            else:
                updated_lines.append(line)
                if "***" in line:
                    updated_lines.append(f"Main pot ${formatted_pot} | Rake ${formatted_rake}")

        self._runs_and_showdowns = "\n".join(updated_lines) + "\n"

    # -------------------------------------------------------------------------
    # Utilities
    # -------------------------------------------------------------------------

    def _smallest_index_finder(self, arr: List[float]) -> int:
        """
        Find the smallest index where the value is less than the maximum
        and that index is not marked as all-in.
        """
        max_val = -inf
        for val in arr:
            if val > max_val:
                max_val = val

        a = 0
        while a < len(arr):
            flag = 0
            for idx in self._alliners:
                if idx == a:
                    flag = 1
                    break
            if arr[a] < max_val and flag == 0:
                break
            a += 1
        return a

    def __str__(self) -> str:
        """Return a debug dump of all segments."""
        return (
            "header\n**********\n"
            f"{self._header}\n\n"
            "preflop\n**********\n"
            f"{self._preflop}\n\n"
            "flop\n**********\n"
            f"{self._flop}\n\n"
            "turn\n**********\n"
            f"{self._turn}\n\n"
            "river\n**********\n"
            f"{self._river}\n\n"
            "summary\n**********\n"
            f"{self._summary}"
        )
