"""Train categories, derived from the train name and number (DECISIONS.md R1-Q5).

The GTFS feed has no category field: every route is route_type 2 (rail). So the
category is read from the name ("RAJDHANI", "MEMU", "LOCAL", "RAPID CARGO") and
the number's first digit, with a manual override table in data/train_overrides.csv.

Two categories are dropped at ingest:
- freight: parcel and cargo services ("RAPID CARGO", "PARCEL SPL", "VP SPL",
  "JPP-RCS"), which carry no passengers;
- suburban: city suburban EMU locals (R1-Q5).
"""

import re
from typing import Final

FREIGHT: Final = "freight"
SUBURBAN: Final = "suburban"
EXCLUDED: Final = frozenset({FREIGHT, SUBURBAN})

# Trains with no reserved seats: shown as "Unreserved, no seat check" (R1-Q5).
UNRESERVED: Final = frozenset({"passenger", "memu", "demu", "emu"})

_FREIGHT = re.compile(r"\b(CARGO|PARCEL|VP|JPP|RCS|GOODS|FREIGHT)\b")
_SUBURBAN = re.compile(r"LOCAL|\bLOCA\b|\b(SUBURBAN|SUB|MRTS|MMTS)\b")
_EMU = re.compile(r"\bEMU\b")
# Number ranges used for suburban trains (3xxxx Kolkata, 4xxxx Chennai,
# Hyderabad MMTS and others, 9xxxx Mumbai and Pune). A train in these ranges
# is suburban unless its name marks it as a regional or long-distance service.
_SUBURBAN_DIGITS: Final = frozenset("349")
# Words that mark such a train as a regional or long-distance service.
_NOT_SUBURBAN = re.compile(r"EXP|MAIL|BHARAT|MEMU|DEMU|PASS|SPL|SPECIAL|SF\b|INTERCITY")

# First match wins.
_BY_NAME: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("vande_bharat", re.compile(r"VANDE\s*BHARAT|VANDEBHARAT|\bVB\b")),
    ("rajdhani", re.compile(r"RAJDHANI|\bRAJ\b")),
    ("jan_shatabdi", re.compile(r"JAN\s*SHATABDI|JANSHATABDI")),
    ("shatabdi", re.compile(r"SHATABDI")),
    ("duronto", re.compile(r"DURONTO")),
    ("garib_rath", re.compile(r"GARIB\s*RATH")),
    ("humsafar", re.compile(r"HUMSAFAR")),
    ("amrit_bharat", re.compile(r"AMRIT\s*BHARAT")),
    ("antyodaya", re.compile(r"ANTYODAYA")),
    ("jan_sadharan", re.compile(r"JAN\s*SADHARAN")),
    ("memu", re.compile(r"MEMU|\bMEX\b")),
    ("demu", re.compile(r"DEMU|\bDMU\b")),
    ("emu", _EMU),
    ("passenger", re.compile(r"PASSENGER|\bPASS\b|\bPGR\b")),
    ("superfast", re.compile(r"\bSF\b|SUPERFAST|\bSFAST\b|\bSUP\b")),
    ("mail_express", re.compile(r"EXP|MAIL|\bEX\b|INTERCITY")),
    ("special", re.compile(r"\bSPL\b|SPECIAL")),
)

# Fallback by the number's first digit, from Indian Railways' numbering scheme.
_BY_FIRST_DIGIT: Final = {
    "0": "special",
    "1": "mail_express",
    "2": "mail_express",
    "5": "passenger",
    "6": "memu",
    "7": "demu",
}


def classify(number: str, name: str) -> str:
    """Category of a train, from its number and name."""
    upper = " ".join(name.upper().split())
    if _FREIGHT.search(upper):
        return FREIGHT
    if _SUBURBAN.search(upper):
        return SUBURBAN
    if _EMU.search(upper) and not re.search(r"\bMEX\b|SPL|SPECIAL", upper):
        # Plain EMUs are city suburban trains; MEX EMUs and EMU specials are not.
        return SUBURBAN
    if number[:1] in _SUBURBAN_DIGITS and not _NOT_SUBURBAN.search(upper):
        return SUBURBAN
    for category, pattern in _BY_NAME:
        if pattern.search(upper):
            return category
    return _BY_FIRST_DIGIT.get(number[:1], "other")
