"""Reactive Dependency-Cascade Engine for AURIC (AUreka 2026 Track UC2).

When a human reviewer overrides a single field (e.g. offer_price_upper
from ₹102 to ₹99):
1. Rejects blank/whitespace rationale (ValueError) and requires a REVIEWER
   (PermissionError).
2. Deep-copies the input DealBundle without mutating v(N) and mints v(N+1).
3. Preserves original extracted field records untouched while adding the new
   OVERRIDDEN active record linked via ``original_field_id``.
4. Traverses the explicit BFS dependency DAG to recompute downstream metrics
   and re-evaluate AU Bank policy compliance tests.
5. Detects flipped rules (e.g. PASS -> FAIL), collects affected Excel cell
   targets, and flags ONLY affected IC Note sections as ``NEEDS_RE_REVIEW``
   while preserving untouched ``APPROVED`` sections.
6. Emits an append-only ``AuditEvent`` capturing actor, role, before/after,
   source, version, and mandatory rationale.

Zero LLM or network imports permitted in this module.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from app.contracts.schemas import (
    AuditEvent,
    BidSimulationRequest,
    CascadeImpactSummary,
    DealBundle,
    ExtractedFieldRecord,
    SourceCitation,
    UserRole,
    new_id,
    utc_now,
)
from app.engine.calculator import compute_metrics
from app.engine.conflict_gate import reconcile_fields
from app.engine.policy import evaluate_policy

_LEGACY_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "valuation_peers": ("valuation", "peer_comparison"),
    "policy_compliance": ("compliance", "bid_sizing"),
    "issue_structure": ("issue_details", "capital_structure"),
    "financial_performance": ("financial_summary",),
    "anchor_demand": ("anchor_book",),
    "risks_governance": ("risk_factors",),
}


def _resolve_field_override(
    new_bundle: DealBundle,
    *,
    field_key: str,
    new_value: str,
    new_source_file: str,
    reason: str,
    actor: str,
    new_rev: int,
    prev_active_record: ExtractedFieldRecord | None = None,
    selected_field_id: str | None = None,
) -> tuple[str | None, str | None, str | None, str]:
    """Append an OVERRIDDEN record for field_key without deleting raw extractions.

    Returns:
        ``(before_value, original_field_id, page_or_section, source_file)``.
    """
    matching = [f for f in new_bundle.fields if f.field_key == field_key]
    active_matches = [f for f in matching if f.is_active]
    template = (
        prev_active_record
        if prev_active_record is not None
        else (active_matches[0] if active_matches else (matching[0] if matching else None))
    )

    before_value = template.value if template is not None else None
    orig_field_id = (
        (template.original_field_id or template.field_id) if template is not None else None
    )
    original = next((f for f in matching if f.field_id == orig_field_id), template)
    original_citation = original.citation if original is not None else None
    has_original_source = original_citation is not None and bool(original_citation.doc_id)
    source_file = new_source_file.strip().lower()
    source_matches = [f for f in matching if f.citation.file_name.strip().lower() == source_file] if source_file else []
    if selected_field_id is not None:
        selected = next((f for f in matching if f.field_id == selected_field_id), None)
        if selected is None or (selected.value or "").strip() != new_value.strip():
            raise ValueError("selected_field_id must identify a source record for the field and selected value.")
    else:
        selected = next(
            (f for f in source_matches if (f.value or "").strip() == new_value.strip()),
            None,
        )
    is_conflict_field = any(f.validation_status == "CONFLICT" for f in matching) or any(
        e.status == "OPEN" and e.category == "CONFLICTING_VALUE" and e.target_key == field_key
        for e in new_bundle.exceptions
    )
    external_source = (
        selected is None
        and new_source_file.strip() not in ("", "Reviewer Override")
        and (not has_original_source or new_source_file.strip() != original_citation.file_name or is_conflict_field)
    )
    # Never bind a disputed field's unmatched value to the losing candidate's citation/crop.
    if selected is not None:
        source = selected
    elif has_original_source and not is_conflict_field:
        source = original
    else:
        source = None
    citation = source.citation if source is not None else None
    page_or_section = (
        f"p.{citation.page_number} / {citation.section}"
        if citation is not None and not external_source and citation.page_number is not None
        else None
    )

    for idx, existing in enumerate(new_bundle.fields):
        if existing.field_key != field_key:
            continue
        # Repair legacy override evidence in the new snapshot only. Raw citations stay intact.
        if (
            has_original_source and existing.original_field_id == orig_field_id
            and existing.validation_status == "OVERRIDDEN" and existing.citation.ocr_engine == "manual"
            and existing.citation.excerpt.startswith("Overridden '")
        ):
            existing = existing.model_copy(update={"citation": original_citation.model_copy(deep=True)})
        new_bundle.fields[idx] = existing.model_copy(update={"is_active": False})

    caveat = f"Human override by {actor}: {reason}"
    # Preserve [CALCULATED] provenance & component expression when confirming a derived summed fact.
    calc_origin = selected or (
        original if (original is not None and (original.value or "").strip() == new_value.strip()) else None
    )
    preserve_calc = (
        calc_origin is not None
        and (calc_origin.caveat or "").startswith("[CALCULATED]")
        and (calc_origin.value or "").strip() == new_value.strip()
    )
    if preserve_calc and calc_origin is not None:
        prior_note = (calc_origin.caveat or "").strip()
        caveat = f"{prior_note} | Confirmed by {actor}: {reason}"
    override_raw = calc_origin.raw_value if (preserve_calc and calc_origin is not None and calc_origin.raw_value) else new_value
    override_citation = SourceCitation(
        doc_id="",
        file_name=new_source_file.strip() or "Human Selection",
        section="Human Override",
        excerpt=f"Human reviewer selection: {new_value} ({reason})",
        ocr_engine="manual",
    )
    if citation is not None:
        override_citation = citation.model_copy(deep=True)
    if selected is not None:
        template = selected
        orig_field_id = selected.field_id
        new_source_file = selected.citation.file_name
    elif source is None:
        orig_field_id = None
    if external_source:
        caveat += f"\nReviewer-supplied source: {new_source_file.strip()}"

    override_record = ExtractedFieldRecord(
        field_id=new_id("fld"),
        deal_id=new_bundle.deal.deal_id,
        revision_id=new_rev,
        field_key=field_key,
        field_name=template.field_name if template is not None else field_key,
        category=template.category if template is not None else "issue",
        raw_value=override_raw,
        value=new_value,
        unit=template.unit if template is not None else "TEXT",
        period=template.period if template is not None else "ISSUE",
        period_months=template.period_months if template is not None else None,
        source_tier=template.source_tier if template is not None else 2,
        citation=override_citation,
        confidence=source.confidence if source is not None else 0.0,
        validation_status="OVERRIDDEN",
        is_active=True,
        is_mandatory=template.is_mandatory if template is not None else True,
        criticality=template.criticality if template is not None else "CRITICAL",
        original_field_id=orig_field_id,
        caveat=caveat,
    )
    new_bundle.fields.append(override_record)

    # Mark matching open field-level exceptions as RESOLVED
    now = utc_now()
    for idx, exc in enumerate(new_bundle.exceptions):
        if (
            exc.status == "OPEN"
            and exc.target_key == field_key
            and exc.category in ("CONFLICTING_VALUE", "MISSING_FIELD", "LOW_CONFIDENCE")
        ):
            new_bundle.exceptions[idx] = exc.model_copy(
                update={
                    "revision_id": new_rev,
                    "status": "RESOLVED",
                    "resolved_by": actor,
                    "selected_value": new_value,
                    "selected_source": new_source_file,
                    "resolution_rationale": reason,
                    "resolved_at": now,
                }
            )

    return before_value, orig_field_id, page_or_section, new_source_file


def apply_override_cascade(
    bundle: DealBundle,
    field_key: str,
    new_value: str,
    new_source_file: str,
    reason: str,
    actor: str,
    actor_role: UserRole = "REVIEWER",
    bid_request: BidSimulationRequest | None = None,
    policy_config: dict[str, Any] | None = None,
    selected_field_id: str | None = None,
) -> tuple[DealBundle, CascadeImpactSummary, AuditEvent]:
    """Apply a human-governed field override and cascade across the deterministic DAG.

    Args:
        bundle: Immutable prior-revision DealBundle (NEVER mutated in place).
        field_key: Canonical key of the field being overridden.
        new_value: Exact normalized replacement value string.
        new_source_file: Source filename supporting the override.
        reason: Mandatory non-empty human rationale.
        actor: Identifier/name of the human user performing the override.
        actor_role: RBAC role (must be ``REVIEWER``).
        bid_request: Optional bid-sizing request for policy re-evaluation.
        policy_config: Optional custom policy YAML dictionary.
        selected_field_id: Optional ID of the selected extracted source record.

    Returns:
        Tuple of ``(new_bundle, cascade_impact_summary, audit_event)``.

    Raises:
        PermissionError: If the actor is not a reviewer.
        ValueError: If ``reason`` is empty/whitespace or ``field_key`` is blank.
    """
    if actor_role != "REVIEWER":
        raise PermissionError(f"Role {actor_role} cannot override deal fields. REVIEWER is required.")
    cleaned_reason = reason.strip() if reason is not None else ""
    if not cleaned_reason:
        raise ValueError("Mandatory non-empty rationale is required to override a field.")
    if not field_key or not field_key.strip():
        raise ValueError("field_key must be non-empty.")

    old_rev = bundle.deal.active_revision
    new_rev = old_rev + 1

    # Reconcile prior revision BEFORE mutating new_bundle.fields so before_value is deterministic
    prev_active_map, _ = reconcile_fields(
        deal_id=bundle.deal.deal_id,
        revision_id=old_rev,
        fields=bundle.fields,
        documents=bundle.documents,
    )

    # Deep copy guarantees v(N) bundle remains 100% untouched
    new_bundle = bundle.model_copy(deep=True)
    new_bundle.deal.active_revision = new_rev
    new_bundle.deal.updated_at = utc_now()

    before_value, orig_field_id, page_or_section, source_file = _resolve_field_override(
        new_bundle,
        field_key=field_key,
        new_value=new_value,
        new_source_file=new_source_file,
        reason=cleaned_reason,
        actor=actor,
        new_rev=new_rev,
        prev_active_record=prev_active_map.get(field_key),
        selected_field_id=selected_field_id,
    )

    # Reconcile active fields and recompute full deterministic DAG
    active_fields, gate_exceptions = reconcile_fields(
        deal_id=new_bundle.deal.deal_id,
        revision_id=new_rev,
        fields=new_bundle.fields,
        documents=new_bundle.documents,
    )
    active_fields = {key: field for key, field in active_fields.items() if field.is_active}
    new_metrics, calc_exceptions = compute_metrics(
        deal=new_bundle.deal,
        active_fields=active_fields,
        anchor_rows=new_bundle.anchor_rows,
        peer_rows=new_bundle.peer_rows,
    )
    new_tests, _, policy_exceptions = evaluate_policy(
        deal=new_bundle.deal,
        active_fields=active_fields,
        metrics=new_metrics,
        bid_request=bid_request,
        policy_config=policy_config,
        exceptions=new_bundle.exceptions + gate_exceptions,
    )

    # Build directed dependency graph and traverse BFS from field_key
    downstream: dict[str, set[str]] = defaultdict(set)
    for metric in new_metrics:
        for up in metric.upstream_keys:
            downstream[up].add(metric.metric_key)
    for test in new_tests:
        for up in test.upstream_keys:
            downstream[up].add(test.rule_key)

    visited: set[str] = {field_key}
    queue: deque[str] = deque([field_key])
    while queue:
        curr = queue.popleft()
        for nxt in downstream.get(curr, ()):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    old_metrics_by_key = {m.metric_key: m for m in bundle.metrics}
    old_tests_by_key = {t.rule_key: t for t in bundle.compliance_tests}
    new_metrics_by_key = {m.metric_key: m for m in new_metrics}

    recomputed_metric_set: set[str] = set()
    for m in new_metrics:
        old_m = old_metrics_by_key.get(m.metric_key)
        if m.metric_key in visited or (old_m is not None and old_m.result != m.result):
            recomputed_metric_set.add(m.metric_key)
    recomputed_metrics = sorted(recomputed_metric_set)

    retested_rule_set: set[str] = set()
    flipped_rules: list[dict[str, str]] = []
    for t in new_tests:
        old_t = old_tests_by_key.get(t.rule_key)
        changed = old_t is not None and (
            old_t.status != t.status or old_t.actual_value != t.actual_value
        )
        if t.rule_key in visited or changed:
            retested_rule_set.add(t.rule_key)
        if old_t is not None and old_t.status != t.status:
            flipped_rules.append(
                {
                    "rule_key": t.rule_key,
                    "rule_name": t.rule_name,
                    "from_status": old_t.status,
                    "to_status": t.status,
                    "before_actual": str(old_t.actual_value),
                    "after_actual": str(t.actual_value),
                }
            )
    retested_rules = sorted(retested_rule_set)

    # Gather affected Excel cell targets & affected IC sections
    excel_cell_set: set[str] = set()
    affected_section_keys: set[str] = set()
    for mk in recomputed_metrics:
        m = new_metrics_by_key[mk]
        excel_cell_set.update(m.excel_targets)
        affected_section_keys.update(m.affected_sections)
    if retested_rules:
        affected_section_keys.add("policy_compliance")
        affected_section_keys.add("compliance")
    if flipped_rules:
        affected_section_keys.add("exec_summary")
        affected_section_keys.add("policy_compliance")
        affected_section_keys.add("compliance")

    # Expand canonical section keys to any legacy section key aliases for backwards compatibility
    for canonical_key in list(affected_section_keys):
        for alias in _LEGACY_SECTION_ALIASES.get(canonical_key, ()):
            affected_section_keys.add(alias)

    trigger_field_ids = {f.field_id for f in bundle.fields if f.field_key == field_key}
    if orig_field_id is not None:
        trigger_field_ids.add(orig_field_id)

    affected_old_metric_ids = {
        old_metrics_by_key[mk].metric_id
        for mk in recomputed_metrics
        if mk in old_metrics_by_key
    }

    flagged_ic_sections: list[str] = []
    preserved_approved_sections: list[str] = []
    stale_msg = (
        f"{field_key} edited in v{new_rev} ({before_value} -> {new_value}): {cleaned_reason}"
    )

    for idx, sec in enumerate(new_bundle.ic_sections):
        references_trigger = (
            bool(trigger_field_ids.intersection(sec.verified_facts))
            or bool(affected_old_metric_ids.intersection(sec.calculated_facts))
        )
        if sec.section_key in affected_section_keys or references_trigger:
            new_bundle.ic_sections[idx] = sec.model_copy(
                update={
                    "revision_id": new_rev,
                    "reviewer_status": "NEEDS_RE_REVIEW",
                    "stale_reason": stale_msg,
                }
            )
            flagged_ic_sections.append(sec.section_key)
        else:
            new_bundle.ic_sections[idx] = sec.model_copy(update={"revision_id": new_rev})
            if sec.reviewer_status == "APPROVED":
                preserved_approved_sections.append(sec.section_key)

    # Keep open findings that cannot be reconstructed from the current candidates.
    document_ids = {doc.doc_id for doc in new_bundle.documents}
    regenerated_conflicts = {exc.target_key for exc in gate_exceptions if exc.category == "CONFLICTING_VALUE"}
    retained_exceptions = [
        exc for exc in new_bundle.exceptions
        if exc.status != "OPEN"
        or (exc.category == "RECONCILIATION_DIFF" and exc.target_key in document_ids)
        or (exc.category == "CONFLICTING_VALUE" and exc.target_key not in regenerated_conflicts)
    ]
    new_bundle.metrics = new_metrics
    new_bundle.compliance_tests = new_tests
    new_bundle.exceptions = retained_exceptions + gate_exceptions + calc_exceptions + policy_exceptions

    audit_event = AuditEvent(
        deal_id=new_bundle.deal.deal_id,
        version=new_rev,
        actor=actor,
        actor_role=actor_role,
        action="FIELD_OVERRIDDEN",
        target_type="FIELD",
        target_key=field_key,
        source_file=source_file,
        page_or_section=page_or_section,
        before_value=before_value,
        after_value=new_value,
        reason=cleaned_reason,
    )
    new_bundle.audit_events.append(audit_event)

    impact = CascadeImpactSummary(
        trigger_key=field_key,
        from_revision=old_rev,
        to_revision=new_rev,
        recomputed_metrics=recomputed_metrics,
        retested_rules=retested_rules,
        flipped_rules=flipped_rules,
        flagged_excel_cells=sorted(excel_cell_set),
        flagged_ic_sections=flagged_ic_sections,
        preserved_approved_sections=preserved_approved_sections,
    )
    return new_bundle, impact, audit_event
