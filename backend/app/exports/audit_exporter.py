"""Audit Trail, Exceptions CSV/JSON Exporter & Role-Based Confidentiality Masking.

Supports UC2 REQ-10 (Exception Report), REQ-17 (Immutable Audit Trail Export),
and REQ-18 (Role-based confidentiality masking for RESTRICTED sources).

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.contracts.schemas import DealBundle, UserRole
from app.exports._helpers import (
    MASKED_PLACEHOLDER,
    get_doc_confidentiality_map,
    is_field_restricted,
    is_restricted_field_key,
)

_INTERNAL_LIMIT_RULE_KEYS = frozenset(
    {
        "RULE_INTERNAL_SINGLE_IPO_10PCT_NW",
        "RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW",
        "RULE_SME_INTERNAL_LIMIT_1_5PCT_NW",
        "RULE_REG_DIRECT_EQUITY_CME_20PCT",
        "RULE_REG_TOTAL_CME_40PCT",
        "RULE_SINGLE_BORROWER_10PCT_CAPFUNDS",
        "RULE_INDUSTRY_GROUP_50CR",
    }
)

_PII_PATTERNS = (
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED-EMAIL]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}(?![\w-])|gh[pousr]_[A-Za-z0-9]{12,}\b)"), "[REDACTED-KEY]"),
    (re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"), "[REDACTED-PAN]"),
    (
        re.compile(
            r"(?<!\w)\+91[\s-]?[6-9]\d{4}[\s-]?\d{5}\b(?!\.\d)"
            r"|\b(?:mobile|mob|phone|tel|contact)\s*[:-]?\s*0?[6-9]\d{4}[\s-]?\d{5}\b(?!\.\d)",
            re.IGNORECASE,
        ),
        "[REDACTED-PHONE]",
    ),
)


def scrub_pii_text(text: str | None) -> str | None:
    """Redact PII and credentials in prose while preserving financial numbers."""
    if text is None:
        return None
    for pattern, placeholder in _PII_PATTERNS:
        text = pattern.sub(placeholder, text)
    return text


def _is_cme_or_internal_rule(rule_key: str) -> bool:
    up = (rule_key or "").strip().upper()
    return (
        up in _INTERNAL_LIMIT_RULE_KEYS
        or "CME" in up
        or "INTERNAL" in up
        or "BORROWER" in up
    )


def _collect_secret_token(raw: str | None, target_set: set[str]) -> None:
    if not raw:
        return
    cleaned = raw.strip()
    if not cleaned or MASKED_PLACEHOLDER in cleaned or cleaned.startswith("[MASKED"):
        return
    # Skip short generic integers/years (e.g. "0", "15", "40", "2026") to avoid corrupting unrelated prose.
    if re.fullmatch(r"-?\d{1,4}", cleaned):
        return
    if len(cleaned) >= 4:
        target_set.add(cleaned)


def _redact_secret_mentions(text: str | None, secrets: set[str]) -> str | None:
    if text is None or not text or not secrets:
        return text
    out = text
    for secret in sorted(secrets, key=len, reverse=True):
        if secret in out:
            pat = re.compile(rf"(?<![0-9A-Za-z.]){re.escape(secret)}(?![0-9A-Za-z.])")
            out = pat.sub(MASKED_PLACEHOLDER, out)
    return out

AUDIT_CSV_COLUMNS = [
    "event_id",
    "deal_id",
    "version",
    "timestamp",
    "actor",
    "actor_role",
    "action",
    "target_type",
    "target_key",
    "source_file",
    "page_or_section",
    "before_value",
    "after_value",
    "reason",
]

EXCEPTIONS_CSV_COLUMNS = [
    "exception_id",
    "deal_id",
    "revision_id",
    "category",
    "severity",
    "target_key",
    "status",
    "summary",
    "candidate_count",
    "candidates_summary",
    "suggested_tier1_id",
    "selected_value",
    "selected_source",
    "resolved_by",
    "resolution_rationale",
    "resolved_at",
]


def mask_bundle_for_role(bundle: DealBundle, role: UserRole) -> DealBundle:
    """Return a deep copy of `bundle` with REQ-18 confidentiality masking applied.

    - `REVIEWER`: Full unmasked visibility across all confidentiality tiers.
    - `ANALYST`: Masks `RESTRICTED` raw excerpts, raw source strings, document paths,
      and restricted text values while keeping authorized normalized numeric fields usable.
    - `AUDITOR`: Masks `RESTRICTED` raw values, field values, excerpts, crop paths, and
      document paths while preserving complete audit trail metadata and exception lineage.
    """
    masked = bundle.model_copy(deep=True)
    if role == "REVIEWER":
        return masked

    doc_conf = get_doc_confidentiality_map(masked)
    restricted_doc_ids = {doc_id for doc_id, tier in doc_conf.items() if tier == "RESTRICTED"}
    restricted_doc_files = {
        doc.file_name for doc in masked.documents if doc.confidentiality == "RESTRICTED"
    }
    restricted_field_ids: set[str] = set()
    restricted_field_keys: set[str] = set()
    strict_restricted_field_ids: set[str] = set()
    strict_restricted_keys: set[str] = set()
    secret_values: set[str] = set()
    strict_secret_values: set[str] = set()

    for doc in masked.documents:
        if doc.confidentiality == "RESTRICTED":
            doc.stored_path = MASKED_PLACEHOLDER

    for fld in masked.fields:
        doc_is_restricted = doc_conf.get(fld.citation.doc_id) == "RESTRICTED"
        caveat_is_restricted = bool(fld.caveat and "RESTRICTED" in fld.caveat.upper())
        if is_field_restricted(fld, doc_conf):
            restricted_field_ids.add(fld.field_id)
            restricted_field_keys.add(fld.field_key.lower())
            _collect_secret_token(fld.value, secret_values)
            _collect_secret_token(fld.raw_value, secret_values)
            if fld.citation.excerpt and len(fld.citation.excerpt.strip()) >= 12:
                secret_values.add(fld.citation.excerpt.strip())

            if doc_is_restricted or caveat_is_restricted:
                strict_restricted_field_ids.add(fld.field_id)
                strict_restricted_keys.add(fld.field_key.lower())
                _collect_secret_token(fld.value, strict_secret_values)
                _collect_secret_token(fld.raw_value, strict_secret_values)
                if fld.citation.excerpt and len(fld.citation.excerpt.strip()) >= 12:
                    strict_secret_values.add(fld.citation.excerpt.strip())

            fld.raw_value = MASKED_PLACEHOLDER
            fld.citation.excerpt = MASKED_PLACEHOLDER
            fld.citation.crop_image_path = None
            if fld.caveat:
                fld.caveat = MASKED_PLACEHOLDER
            if role == "AUDITOR" or fld.unit in {"TEXT", "RATING", "DATE"}:
                fld.value = MASKED_PLACEHOLDER
    active_secrets = secret_values if role == "AUDITOR" else strict_secret_values

    for fld in masked.fields:
        fld.citation.excerpt = scrub_pii_text(_redact_secret_mentions(fld.citation.excerpt, active_secrets)) or ""
        fld.caveat = scrub_pii_text(_redact_secret_mentions(fld.caveat, active_secrets))
        fld.raw_value = scrub_pii_text(fld.raw_value)
        fld.value = scrub_pii_text(fld.value)

    for exc in masked.exceptions:
        cand_restricted = False
        new_candidates: list[dict[str, Any]] = []
        for cand in exc.candidates:
            c_copy = dict(cand)
            is_cand_res = (
                c_copy.get("doc_id") in restricted_doc_ids
                or c_copy.get("field_id") in (
                    restricted_field_ids if role == "AUDITOR" else strict_restricted_field_ids
                )
                or (role == "AUDITOR" and is_restricted_field_key(exc.target_key))
            )
            if is_cand_res:
                cand_restricted = True
                c_copy["value"] = MASKED_PLACEHOLDER
                if "raw_value" in c_copy:
                    c_copy["raw_value"] = MASKED_PLACEHOLDER
            else:
                for key in ("value", "raw_value", "excerpt"):
                    if isinstance(c_copy.get(key), str):
                        c_copy[key] = scrub_pii_text(_redact_secret_mentions(c_copy[key], active_secrets))
            new_candidates.append(c_copy)
        exc.candidates = new_candidates

        tk_low = exc.target_key.lower()
        exc_is_restricted = (
            cand_restricted
            or exc.target_key in restricted_doc_ids
            or tk_low in (restricted_field_keys if role == "AUDITOR" else strict_restricted_keys)
            or (
                role == "AUDITOR"
                and (is_restricted_field_key(exc.target_key) or _is_cme_or_internal_rule(exc.target_key))
            )
        )
        if exc_is_restricted:
            exc.summary = f"{MASKED_PLACEHOLDER} Restricted target exception ({exc.category})."
            if exc.selected_value is not None:
                exc.selected_value = MASKED_PLACEHOLDER
            if exc.resolution_rationale is not None:
                exc.resolution_rationale = MASKED_PLACEHOLDER
        else:
            exc.summary = _redact_secret_mentions(exc.summary, active_secrets) or exc.summary
            exc.selected_value = _redact_secret_mentions(exc.selected_value, active_secrets)
            exc.resolution_rationale = _redact_secret_mentions(
                exc.resolution_rationale, active_secrets
            )
        exc.selected_value = scrub_pii_text(exc.selected_value)
        exc.summary = scrub_pii_text(exc.summary) or ""
        exc.resolution_rationale = scrub_pii_text(exc.resolution_rationale)

    for ev in masked.audit_events:
        tk_low = ev.target_key.lower()
        ev_is_restricted = (
            ev.target_key in restricted_doc_ids
            or (ev.source_file in restricted_doc_files)
            or tk_low in (restricted_field_keys if role == "AUDITOR" else strict_restricted_keys)
            or (
                role == "AUDITOR"
                and (
                    is_restricted_field_key(ev.target_key)
                    or _is_cme_or_internal_rule(ev.target_key)
                    or ev.target_type == "BID_SIM"
                )
            )
        )
        if ev_is_restricted:
            if ev.before_value is not None:
                ev.before_value = MASKED_PLACEHOLDER
            if ev.after_value is not None:
                ev.after_value = MASKED_PLACEHOLDER
            ev.reason = MASKED_PLACEHOLDER
        else:
            ev.before_value = _redact_secret_mentions(ev.before_value, active_secrets)
            ev.after_value = _redact_secret_mentions(ev.after_value, active_secrets)
            ev.reason = _redact_secret_mentions(ev.reason, active_secrets) or ev.reason
        ev.before_value = scrub_pii_text(ev.before_value)
        if ev.action == "COMMENT_ADDED" and ev.after_value is not None:
            # A stored preview may end in the middle of a secret. Readers have the scrubbed comment.
            ev.after_value = MASKED_PLACEHOLDER
        else:
            ev.after_value = scrub_pii_text(ev.after_value)
        ev.reason = scrub_pii_text(ev.reason) or ""

    for ct in masked.compliance_tests:
        if role == "AUDITOR" and _is_cme_or_internal_rule(ct.rule_key):
            for attr in (
                "threshold",
                "limit_amount",
                "actual_value",
                "current_utilisation",
                "post_bid_utilisation",
                "pre_bid_headroom",
                "headroom",
                "reviewer_note",
            ):
                if getattr(ct, attr) is not None:
                    setattr(ct, attr, MASKED_PLACEHOLDER)
            ct.auto_blocked_reason = _redact_secret_mentions(
                ct.auto_blocked_reason, active_secrets
            )
        else:
            ct.actual_value = _redact_secret_mentions(ct.actual_value, active_secrets)
            ct.reviewer_note = _redact_secret_mentions(ct.reviewer_note, active_secrets)
            ct.auto_blocked_reason = _redact_secret_mentions(
                ct.auto_blocked_reason, active_secrets
            )

    for sec in masked.ic_sections:
        for src in sec.sources:
            if src.doc_id in restricted_doc_ids or (
                role == "AUDITOR" and doc_conf.get(src.doc_id) == "INTERNAL_REDACTED"
            ):
                src.excerpt = MASKED_PLACEHOLDER
                src.crop_image_path = None
            else:
                src.excerpt = scrub_pii_text(_redact_secret_mentions(src.excerpt, active_secrets)) or ""
        if role == "AUDITOR" and sec.section_key.lower() in {
            "policy_compliance",
            "compliance",
            "policy_limits",
        }:
            sec.narrative = (
                f"{MASKED_PLACEHOLDER} AU Bank internal CME and exposure compliance "
                "narrative is restricted for role AUDITOR."
            )
            if sec.stale_reason:
                sec.stale_reason = (
                    f"{MASKED_PLACEHOLDER} Restricted compliance input updated; human re-review required."
                )
        else:
            sec.narrative = _redact_secret_mentions(sec.narrative, active_secrets) or sec.narrative
            if sec.stale_reason:
                sr_low = sec.stale_reason.lower()
                sr_targets = restricted_field_keys if role == "AUDITOR" else strict_restricted_keys
                if any(k in sr_low for k in sr_targets) or (
                    role == "AUDITOR" and is_restricted_field_key(sr_low.split(" ", 1)[0])
                ):
                    sec.stale_reason = (
                        f"{MASKED_PLACEHOLDER} Restricted input updated; human re-review required."
                    )
                else:
                    sec.stale_reason = _redact_secret_mentions(sec.stale_reason, active_secrets)
        sec.narrative = scrub_pii_text(sec.narrative) or ""

    for cmt in masked.comments:
        tk_low = cmt.target_key.lower()
        cmt_is_restricted = (
            tk_low in (restricted_field_keys if role == "AUDITOR" else strict_restricted_keys)
            or (
                role == "AUDITOR"
                and (is_restricted_field_key(cmt.target_key) or _is_cme_or_internal_rule(cmt.target_key))
            )
        )
        if cmt_is_restricted:
            cmt.body = MASKED_PLACEHOLDER
        else:
            cmt.body = _redact_secret_mentions(cmt.body, active_secrets) or cmt.body
        cmt.body = scrub_pii_text(cmt.body) or cmt.body

    return masked


def export_exceptions_csv(
    bundle: DealBundle,
    out_path: Path,
    role: UserRole = "REVIEWER",
) -> Path:
    """Export all ExceptionRecord entries to UTF-8 CSV."""
    safe_bundle = mask_bundle_for_role(bundle, role)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=EXCEPTIONS_CSV_COLUMNS)
        writer.writeheader()
        for exc in safe_bundle.exceptions:
            cand_parts = []
            for cand in exc.candidates:
                src = cand.get("file") or cand.get("file_name") or cand.get("source") or "Doc"
                pg = cand.get("page") or cand.get("page_number")
                tier = cand.get("source_tier")
                val = cand.get("value")
                loc = f"{src} p.{pg}" if pg is not None else str(src)
                prefix = f"T{tier} " if tier is not None else ""
                cand_parts.append(f"{prefix}[{loc}]={val}")
            writer.writerow(
                {
                    "exception_id": exc.exception_id,
                    "deal_id": exc.deal_id,
                    "revision_id": exc.revision_id,
                    "category": exc.category,
                    "severity": exc.severity,
                    "target_key": exc.target_key,
                    "status": exc.status,
                    "summary": exc.summary,
                    "candidate_count": len(exc.candidates),
                    "candidates_summary": " | ".join(cand_parts),
                    "suggested_tier1_id": exc.suggested_tier1_id or "",
                    "selected_value": exc.selected_value or "",
                    "selected_source": exc.selected_source or "",
                    "resolved_by": exc.resolved_by or "",
                    "resolution_rationale": exc.resolution_rationale or "",
                    "resolved_at": exc.resolved_at.isoformat() if exc.resolved_at else "",
                }
            )
    return out_path


def export_audit_csv(
    bundle: DealBundle,
    out_path: Path,
    role: UserRole = "REVIEWER",
) -> Path:
    """Export every immutable AuditEvent to UTF-8 CSV with required audit columns."""
    safe_bundle = mask_bundle_for_role(bundle, role)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=AUDIT_CSV_COLUMNS)
        writer.writeheader()
        for ev in safe_bundle.audit_events:
            writer.writerow(
                {
                    "event_id": ev.event_id,
                    "deal_id": ev.deal_id,
                    "version": ev.version,
                    "timestamp": ev.timestamp.isoformat(),
                    "actor": ev.actor,
                    "actor_role": ev.actor_role,
                    "action": ev.action,
                    "target_type": ev.target_type,
                    "target_key": ev.target_key,
                    "source_file": ev.source_file or "",
                    "page_or_section": ev.page_or_section or "",
                    "before_value": "" if ev.before_value is None else ev.before_value,
                    "after_value": "" if ev.after_value is None else ev.after_value,
                    "reason": ev.reason,
                }
            )
    return out_path


def export_audit_json(
    bundle: DealBundle,
    out_path: Path,
    role: UserRole = "REVIEWER",
) -> Path:
    """Export full immutable AuditEvent stream + document inventory + exception stats as JSON."""
    safe_bundle = mask_bundle_for_role(bundle, role)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    exc_status_counts = Counter(e.status for e in safe_bundle.exceptions)
    exc_cat_counts = Counter(e.category for e in safe_bundle.exceptions)

    payload = {
        "schema_version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "export_role": role,
        "governance_notice": (
            "Append-only AURIC audit log. Decision-support only — human Investment Committee "
            "approval is mandatory for every investment action."
        ),
        "deal": {
            "deal_id": safe_bundle.deal.deal_id,
            "issuer_name": safe_bundle.deal.issuer_name,
            "symbol": safe_bundle.deal.symbol,
            "segment": safe_bundle.deal.segment,
            "offer_structure": safe_bundle.deal.offer_structure,
            "active_revision": safe_bundle.deal.active_revision,
            "policy_version": safe_bundle.deal.policy_version,
            "is_synthetic": safe_bundle.deal.is_synthetic,
        },
        "document_inventory": [
            {
                "doc_id": d.doc_id,
                "file_name": d.file_name,
                "doc_type": d.doc_type,
                "source_tier": d.source_tier,
                "language": d.language,
                "version_or_date": d.version_or_date,
                "retrieved_at": d.retrieved_at.isoformat() if d.retrieved_at else None,
                "source_owner": d.source_owner,
                "confidentiality": d.confidentiality,
                "sha256": d.sha256,
                "page_count": d.page_count,
                "is_scanned": d.is_scanned,
                "is_stale": d.is_stale,
            }
            for d in safe_bundle.documents
        ],
        "exception_summary": {
            "total": len(safe_bundle.exceptions),
            "by_status": dict(exc_status_counts),
            "by_category": dict(exc_cat_counts),
        },
        "audit_event_count": len(safe_bundle.audit_events),
        "audit_events": [ev.model_dump(mode="json") for ev in safe_bundle.audit_events],
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_path
