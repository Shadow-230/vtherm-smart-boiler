"""What is left of the modulation cap (I13.7, removed in I14.3): its release.

The owner removed the cap for good (2026-11-29, plan I14 decision 4): a boiler's power is the
boiler's — an installer matches it in the boiler, and a cap moved from Home Assistant gave no
shown gain. An earlier version may have left a cap in the boiler or its gateway; control releases
it once, at its first start after the upgrade, and checks the release where the cap's number
entity reads back what it holds (``modulation_cap.py``).

No Home Assistant imports.
"""

from __future__ import annotations

# The boiler's own maximum again: what a release writes where the cap had a number entity.
RELEASED_PCT = 100.0
# The release's read-back (the entity path): it shows the release within this, once it has had
# this long to report.
READ_BACK_TOLERANCE_PCT = 1.0
READ_BACK_WAIT_S = 120.0


def read_back_shows(shown: float | None, written: float) -> bool | None:
    """Whether a read-back shows the value written: ``None`` while it shows nothing."""
    if shown is None:
        return None
    return abs(shown - written) <= READ_BACK_TOLERANCE_PCT
