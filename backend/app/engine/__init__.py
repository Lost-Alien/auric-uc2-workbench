"""Deterministic Calculation, Conflict Gate, Policy & Cascade Engine (AURIC UC2).

Zero LLM or network imports permitted anywhere inside this package.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from app.engine.calculator import (
    CRORE,
    compute_metrics,
    decimal_to_str,
    field_value_in_cr,
    round_display,
    to_decimal,
)
from app.engine.cascade import apply_override_cascade
from app.engine.conflict_gate import (
    DOC_TYPE_DEFAULT_TIER,
    LOW_CONFIDENCE_THRESHOLD,
    SOURCE_HIERARCHY,
    reconcile_fields,
)
from app.engine.policy import (
    DEFAULT_POLICY_PATH,
    evaluate_policy,
    load_policy_config,
    simulate_bid,
)

__all__ = [
    "CRORE",
    "DEFAULT_POLICY_PATH",
    "DOC_TYPE_DEFAULT_TIER",
    "LOW_CONFIDENCE_THRESHOLD",
    "SOURCE_HIERARCHY",
    "apply_override_cascade",
    "compute_metrics",
    "decimal_to_str",
    "evaluate_policy",
    "field_value_in_cr",
    "load_policy_config",
    "reconcile_fields",
    "round_display",
    "simulate_bid",
    "to_decimal",
]
