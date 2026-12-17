"""Which travel classes to ask about for a train (DECISIONS.md R1-Q8).

The timetable has no class data, so the list is guessed from the train's
category *(design suggestion)*. The provider's answer is what counts: a class
the train does not have comes back as "not available".
"""

from typing import Final

CLASSES: Final = ("1A", "2A", "3A", "3E", "SL", "CC", "EC", "2S")
DEFAULT_CLASS: Final = "3A"

_BY_CATEGORY: Final[dict[str, tuple[str, ...]]] = {
    "shatabdi": ("CC", "EC"),
    "vande_bharat": ("CC", "EC"),
    "jan_shatabdi": ("CC", "2S"),
    "rajdhani": ("3A", "2A", "1A"),
    "duronto": ("3A", "2A", "1A", "SL"),
    "humsafar": ("3A", "3E", "SL"),
    "garib_rath": ("3A", "CC"),
    "antyodaya": ("2S",),
    "jan_sadharan": ("2S",),
    "amrit_bharat": ("SL", "2S"),
}
_DEFAULT: Final = ("3A", "2A", "1A", "SL", "3E")
_CHAIR_FOR: Final = {"1A": "EC", "2A": "CC", "3A": "CC", "3E": "CC", "SL": "CC"}
_SLEEPER_FOR: Final = {"CC": "3A", "EC": "2A", "2S": "SL"}


def classes_for(category: str) -> tuple[str, ...]:
    return _BY_CATEGORY.get(category, _DEFAULT)


def preferred_for(category: str, preferred: str) -> str:
    """The class to check on this train when only one can be checked: the
    user's preferred class, or its nearest equivalent on chair-car or
    sleeper-only trains."""
    have = classes_for(category)
    if preferred in have:
        return preferred
    for alt in (_CHAIR_FOR.get(preferred), _SLEEPER_FOR.get(preferred)):
        if alt in have:
            return alt
    return have[0]
