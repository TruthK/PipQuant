"""Domain values for one Zhihu intelligence run.

The plugin no longer stores content state or run history.  These values are
the handoff contract between the crawler, the Python shell and the Pi skill.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

CONTENT_TYPE_ANSWER = "answer"


@dataclass(frozen=True, slots=True)
class Creator:
    """A configured Zhihu author.  ``name`` is the label used in briefs."""

    id: str
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class TimeWindow:
    """Closed interval [start, end] used by one run."""

    start: datetime
    end: datetime

    def contains(self, value: datetime) -> bool:
        return self.start <= value <= self.end


@dataclass(frozen=True, slots=True)
class RawContent:
    """One crawled answer, before the Pi skill judges relevance."""

    content_id: str
    content_type: str
    creator_id: str
    creator_name: str
    title: str
    summary: str
    body: str
    published_at: datetime
    url: str
    source: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.content_id, self.content_type)
