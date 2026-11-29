"""DuckDB persistence adapter.

The rest of the system talks to this package, not to DuckDB tables or SQL.
"""

from __future__ import annotations

from .state_record import (
    STATE_COLUMNS,
    state_from_record,
    state_to_document,
    state_to_record,
)
from .store import (
    connect,
    init_db,
    latest_bar_time,
    load_analysis_states,
    load_bars,
    load_data_updates,
    load_latest_analysis_state,
    record_data_updates,
    save_analysis_states,
    upsert_bars,
)

__all__ = [
    "STATE_COLUMNS",
    "connect",
    "init_db",
    "latest_bar_time",
    "load_analysis_states",
    "load_bars",
    "load_data_updates",
    "load_latest_analysis_state",
    "record_data_updates",
    "save_analysis_states",
    "state_from_record",
    "state_to_document",
    "state_to_record",
    "upsert_bars",
]
