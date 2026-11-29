"""State record adapter.

One place owns the mapping between the ``StateResult`` value object, the
DuckDB ``analysis_states`` columns and the report JSON document.  Analysis
stays free of persistence and serialization concerns.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:
    from ..analysis import StateResult

STATE_COLUMNS = [
    "symbol",
    "timeframe",
    "as_of",
    "trend",
    "top_stage",
    "bottom_stage",
    "rebound_stage",
    "reversal_direction",
    "reversal_level",
    "confidence",
    "evidence_json",
    "risk_json",
    "state_change_json",
    "relative_strength_json",
    "rule_version",
]


def state_to_record(
    state: StateResult,
    rule_version: str,
    relative_strength: Mapping[str, object] | None = None,
) -> dict[str, Any]:
    return {
        "symbol": state.symbol,
        "timeframe": state.timeframe,
        "as_of": pd.Timestamp(state.as_of),
        "trend": state.trend,
        "top_stage": state.top_stage,
        "bottom_stage": state.bottom_stage,
        "rebound_stage": state.rebound_stage,
        "reversal_direction": state.reversal_direction,
        "reversal_level": state.reversal_level,
        "confidence": state.confidence,
        "evidence_json": json.dumps(state.evidence, ensure_ascii=False),
        "risk_json": json.dumps(state.risks, ensure_ascii=False),
        "state_change_json": json.dumps(
            state.state_change, ensure_ascii=False, default=str
        ),
        "relative_strength_json": json.dumps(
            relative_strength or {}, ensure_ascii=False, default=str
        ),
        "rule_version": rule_version,
    }


def state_from_record(row: Mapping[str, Any]) -> StateResult:
    """Restore a state from an ``analysis_states`` row.

    Relative strength is stored per symbol rather than per state, and
    ``data_points`` is not persisted, so neither is restored here.
    """

    from ..analysis import StateResult

    def clean(value):
        return (
            None
            if value is None or (isinstance(value, float) and pd.isna(value))
            else value
        )

    return StateResult(
        symbol=row["symbol"],
        timeframe=row["timeframe"],
        as_of=pd.Timestamp(row["as_of"]).to_pydatetime(),
        trend=clean(row.get("trend")),
        top_stage=clean(row.get("top_stage")),
        bottom_stage=clean(row.get("bottom_stage")),
        rebound_stage=clean(row.get("rebound_stage")),
        reversal_direction=clean(row.get("reversal_direction")),
        reversal_level=clean(row.get("reversal_level")),
        confidence=clean(row.get("confidence")),
        evidence=_json_list(row.get("evidence_json")),
        risks=_json_list(row.get("risk_json")),
        state_change=_json_dict(row.get("state_change_json")),
    )


def _json_list(value: object) -> list:
    if not isinstance(value, str) or not value:
        return []
    parsed = json.loads(value)
    return parsed if isinstance(parsed, list) else []


def _json_dict(value: object) -> dict:
    if not isinstance(value, str) or not value:
        return {}
    parsed = json.loads(value)
    return parsed if isinstance(parsed, dict) else {}


def state_to_document(state: StateResult) -> dict[str, Any]:
    return {
        "timeframe": state.timeframe,
        "trend": state.trend,
        "primary_state": state.primary_state,
        "auxiliary_states": state.auxiliary_states,
        "top_stage": state.top_stage,
        "bottom_stage": state.bottom_stage,
        "rebound_stage": state.rebound_stage,
        "reversal_direction": state.reversal_direction,
        "reversal_level": state.reversal_level,
        "confidence": state.confidence,
        "evidence": state.evidence,
        "risks": state.risks,
        "data_points": state.data_points,
        "state_change": state.state_change,
    }
