"""A-share continuous-session bar labels.

BaoStock labels a 5-minute bar by its *end* time: the first bar is 09:35 and the
last is 15:00.  Keeping this knowledge in one place prevents the data validator
and the intraday feature calculator from drifting apart.
"""

from __future__ import annotations

import pandas as pd

BAR_LABEL_RANGES = (("09:35", "11:30"), ("13:05", "15:00"))

# Continuous trading windows as AKQuant expects them.  The label ranges above
# are shifted by one bar because BaoStock labels a 5-minute bar by its end.
SESSION_WINDOWS = (("09:30", "11:30"), ("13:00", "15:00"))


def session_labels_until(label: str | None = None) -> tuple[str, ...]:
    """Return 5-minute bar-end labels up to ``label`` (inclusive)."""

    labels: list[str] = []
    for start, end in BAR_LABEL_RANGES:
        current = pd.Timestamp(f"2000-01-01 {start}")
        last = pd.Timestamp(f"2000-01-01 {end}")
        while current <= last:
            text = current.strftime("%H:%M")
            if label is None or text <= label:
                labels.append(text)
            current += pd.offsets.Minute(5)
    return tuple(labels)


def is_session_label(label: str) -> bool:
    return label in set(session_labels_until("15:00"))
