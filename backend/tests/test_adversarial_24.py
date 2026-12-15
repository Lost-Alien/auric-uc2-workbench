"""24 deterministic clean-room probes. All fixtures are SYNTHETIC DEMO DATA.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import ast
import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest
from docx import Document

from app.contracts.schemas import (
    AuditEvent,
    BidSimulationRequest,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExtractedFieldRecord,
    PeerCompanyRow,
    ReviewerComment,
    SourceCitation,
)
from app.engine import (
    apply_override_cascade,
    compute_metrics,
    evaluate_policy,
    reconcile_fields,
    simulate_bid,
)
from app.exports import export_ic_note_docx, export_ipo_working_xlsx, mask_bundle_for_role
from app.ingestion.traceability import (
    excerpt_matches_page,
    normalize_trace_text,
    verify_bundle_traceability,
)
from app.storage.db import AuricStore


def _field(key: str, value: str | None, **kwargs) -> ExtractedFieldRecord:
    return ExtractedFieldRecord(
        deal_id="synthetic",
        field_id=f"f_{key}",
        field_key=key,
        field_name=key,
        category="financial",
        value=value,
        raw_value=value,
        citation=SourceCitation(
            doc_id="doc",
            file_name="SYNTHETIC.pdf",
            page_number=1,
            section="Synthetic fixture",
            excerpt="Synthetic revenue Rs. 520 crore",
        ),
        **kwargs,
    )


def _bundle(segment: str = "MAINBOARD") -> DealBundle:
    values = {
        "offer_price_lower": ("102", "INR"),
        "offer_price_upper": ("102", "INR"),
        "post_issue_shares": ("200000000", "SHARES"),
        "lot_size": ("100", "COUNT"),
        "total_offer_shares": ("40000000", "SHARES"),
        "fresh_issue_shares": ("0", "SHARES"),
        "promoter_shares_post": ("100000000", "SHARES"),
        "bank_paid_up_capital_and_reserves_cr": ("30000", "INR_CR"),
        "bank_net_worth_cr": ("25000", "INR_CR"),
        "bank_capital_funds_tier1_tier2_cr": ("35000", "INR_CR"),
        "bank_existing_cme_total_cr": ("100", "INR_CR"),
    }
    fields = [_field(k, v, unit=u) for k, (v, u) in values.items()]
    for key, value in {
        "revenue_fy26": "520",
        "revenue_fy25": "450",
        "ebitda_fy26": "110",
        "pat_fy26": "60",
        "pat_fy25": "50",
        "pat_fy24": "40",
        "net_worth_fy26": "300",
        "total_debt_fy26": "30",
        "cash_and_eq_fy26": "45",
    }.items():
        fields.append(
            _field(key, value, unit="INR_CR", period=key.rsplit("_", 1)[-1].upper(), period_months=12)
        )
    return DealBundle(
        deal=DealSummary(
            deal_id="synthetic", issuer_name="SYNTHETIC DEMO DATA", segment=segment, is_synthetic=True
        ),
        documents=[
            DocumentRecord(
                doc_id="doc",
                deal_id="synthetic",
                file_name="SYNTHETIC.pdf",
                doc_type="RHP",
                source_tier=1,
                sha256="a" * 64,
                page_count=2,
            )
        ],
        fields=fields,
    )


def _config() -> dict:
    # Fictional policy clauses exist only within this synthetic test policy.
    keys = ["RULE_MIN_MCAP_2000CR", "RULE_BANK_HOLDING_LT_1PCT", "RULE_INDUSTRY_GROUP_50CR"]

    def rule(key: str) -> dict:
        return {
            "rule_key": key,
            "rule_name": key,
            "policy_clause": "SYNTHETIC_TEST_ONLY",
            "operator": ">=" if "MCAP" in key else ("<=" if "GROUP" in key else "<"),
            "threshold": (
                "2000" if "MCAP" in key else ("50" if "GROUP" in key else ("5" if "SME" in key else "1"))
            ),
        }

    return {
        "policy_version": "SYNTHETIC_TEST_ONLY",
        "is_verified_policy": True,
        "bank_capital_defaults": {
            "paid_up_capital_and_reserves_cr": "30000",
            "net_worth_cr": "25000",
            "capital_funds_tier1_tier2_cr": "35000",
            "existing_cme_total_cr": "100",
        },
        "segments": {
            "MAINBOARD": {"rules": [rule(k) for k in keys]},
            "SME": {"rules": [rule("RULE_SME_BANK_HOLDING_LT_5PCT")]},
        },
    }


@pytest.fixture
def synthetic_export_policy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.exports.excel_exporter.load_policy_config", _config)
    monkeypatch.setattr("app.exports.word_exporter.load_policy_config", _config)


def _active(bundle: DealBundle) -> dict:
    return {f.field_key: f for f in bundle.fields}


def _set(bundle: DealBundle, key: str, value: str) -> None:
    f = _active(bundle)[key]
    f.value = f.raw_value = value


def _metrics(bundle: DealBundle) -> dict:
    bundle.metrics, _ = compute_metrics(bundle.deal, _active(bundle), [], bundle.peer_rows)
    return {m.metric_key: m for m in bundle.metrics}


def _evaluate(bundle: DealBundle, request=None, config=None):
    _metrics(bundle)
    return evaluate_policy(
        bundle.deal, _active(bundle), bundle.metrics, bid_request=request, policy_config=config or _config()
    )


def _bid(amount: str = "1", **kwargs) -> BidSimulationRequest:
    return BidSimulationRequest(proposed_application_cr=amount, expected_qib_oversubscription_x="1", **kwargs)


def test_adv_01_valid_traceability_and_normalization() -> None:
    b = _bundle()
    pages = {("doc", 1): "SYNTHETIC revenue ₹520 crore"}
    assert verify_bundle_traceability(b, pages)["coverage_pct"] == 100.0
    assert normalize_trace_text("Ｒｓ.\u00a0520\n crore") == normalize_trace_text("₹520 crore")
    assert normalize_trace_text("?520 crore") == normalize_trace_text("Rs. 520 crore")
    assert excerpt_matches_page("revenue Rs. 520 croxe", pages[("doc", 1)])[0]
    assert excerpt_matches_page("", "")[0] is False
    assert normalize_trace_text("RSVP") == "rsvp"
    assert normalize_trace_text("RSVP") != normalize_trace_text("Rs. VP")
    b.fields.append(_field("missing", None))
    assert verify_bundle_traceability(b)["total_material_fields"] == len(b.fields) - 1


def test_adv_02_out_of_range_page_and_unknown_document() -> None:
    b = _bundle()
    b.fields[0].citation.page_number = 3
    assert "INVALID_PAGE_NUMBER" in verify_bundle_traceability(b)["failures"][0]["reasons"]
    b.fields[0].citation.doc_id = "nonexistent"
    assert "UNKNOWN_DOCUMENT" in verify_bundle_traceability(b)["failures"][0]["reasons"]


def test_adv_03_zero_page_and_blank_excerpt() -> None:
    b = _bundle()
    for page in (0, -1, None):
        b.fields[0].citation.page_number = page
        assert not verify_bundle_traceability(b)["all_passed"]
    b.fields[0].citation.page_number = 1
    b.fields[0].citation.excerpt = " \t\n"
    assert "EMPTY_EXCERPT" in verify_bundle_traceability(b)["failures"][0]["reasons"]


def test_adv_04_hallucinated_excerpt_rejected() -> None:
    b = _bundle()
    b.fields[0].citation.excerpt = "zzzz fabricated lunar acquisition"
    report = verify_bundle_traceability(b, {("doc", 1): "Synthetic revenue Rs. 520 crore"})
    assert not report["all_passed"] and report["failures"]
    assert report["failures"][0]["match_ratio"] < 0.80
    assert report["passed_count"] == len(b.fields) - 1


def test_adv_05_unrounded_market_cap_boundary() -> None:
    b = _bundle()
    for cap, expected in (("1999.99999", "FAIL"), ("2000.00000", "PASS")):
        price = str(Decimal(cap) * Decimal("10000000") / Decimal("200000000"))
        _set(b, "offer_price_lower", price)
        _set(b, "offer_price_upper", price)
        tests, _, _ = _evaluate(b)
        assert tests[0].status == expected
        assert Decimal(_metrics(b)["post_issue_mcap_upper_cr"].result) == Decimal(cap)


def test_adv_06_mainboard_strict_holding_cap() -> None:
    b = _bundle()
    for shares, expected in (("2000000", False), ("1999800", True)):
        amount = str(Decimal(shares) * Decimal("102") / Decimal("10000000"))
        tests, sim, _ = _evaluate(b, _bid(amount))
        holding = next(t for t in tests if "HOLDING" in t.rule_key)
        assert holding.status == ("PASS" if expected else "FAIL")
        assert sim.bank_holding_pass is expected
        assert sim.lot_floored_allotment_shares == int(shares)
        assert Decimal(sim.post_allotment_bank_holding_pct) == Decimal(shares) / Decimal("2000000")


def test_adv_07_sme_strict_lot_cap() -> None:
    b = _bundle("SME")
    for shares, expected in (("10000000", False), ("9999900", True)):
        amount = str(Decimal(shares) * Decimal("102") / Decimal("10000000"))
        tests, sim, _ = _evaluate(b, _bid(amount))
        holding = next(t for t in tests if "HOLDING" in t.rule_key)
        assert holding.status == ("PASS" if expected else "FAIL")
        assert sim.bank_holding_pass is expected
        assert sim.lot_floored_allotment_shares % 100 == 0
        assert (Decimal(sim.post_allotment_bank_holding_pct) < Decimal("5")) is expected


def test_adv_08_industry_group_exact_boundary() -> None:
    b = _bundle()
    for existing, expected in (("49.00000", True), ("49.00001", False)):
        tests, sim, _ = _evaluate(b, _bid("1", existing_industry_group_allotment_cr=existing))
        group = next(t for t in tests if t.rule_key == "RULE_INDUSTRY_GROUP_50CR")
        assert group.status == ("PASS" if expected else "FAIL")
        assert sim.industry_group_pass is expected
        assert Decimal(sim.industry_group_post_allotment_cr) == Decimal(existing) + Decimal("1")


def test_adv_09_zero_revenue_does_not_crash() -> None:
    b = _bundle()
    _set(b, "revenue_fy26", "0")
    metrics = _metrics(b)
    blocked = [m for m in metrics.values() if m.exception_status == "DIV_BY_ZERO"]
    assert blocked and all(m.result is None for m in blocked)


def test_adv_10_nonpositive_denominators() -> None:
    b = _bundle()
    for value in ("-1", "0"):
        _set(b, "net_worth_fy26", value)
        _set(b, "ebitda_fy26", value)
        m = _metrics(b)
        assert m["ev_ebitda_upper"].exception_status == "NEG_DENOM"
        # Baseline distinguishes zero (DIV_BY_ZERO) from negative net worth.
        assert m["pb_ratio_upper"].exception_status == ("DIV_BY_ZERO" if value == "0" else "NEG_DENOM")
        assert m["pb_ratio_upper"].result is None


def test_adv_11_stub_periods_block_growth() -> None:
    for months in (3, 6):
        b = _bundle()
        b.fields.append(_field("revenue_stub", "80", unit="INR_CR", period="STUB", period_months=months))
        m = _metrics(b)["revenue_stub_vs_fy26_growth"]
        assert m.exception_status == "PERIOD_MISMATCH" and m.result is None


def test_adv_12_dual_band_is_conditional() -> None:
    b = _bundle()
    _set(b, "offer_price_lower", "97.5")
    tests, _, _ = _evaluate(b)
    assert tests[0].status == "CONDITIONAL"


def test_adv_13_price_override_cascade_is_immutable() -> None:
    b = _bundle()
    _evaluate(b)
    before = b.model_dump_json()
    sim = simulate_bid(
        b.deal, _active(b), b.metrics, None, _bid(offer_price_override="99"), policy_config=_config()
    )
    assert not sim.is_deal_eligible and sim.max_valid_application_cr == "0"
    updated, impact, event = apply_override_cascade(
        b,
        "offer_price_upper",
        "99",
        "SYNTHETIC reviewer",
        "Synthetic correction",
        "tester",
        policy_config=_config(),
        bid_request=_bid(),
    )
    assert b.model_dump_json() == before
    assert updated.deal.active_revision == 2 and impact.to_revision == 2
    assert event.before_value == "102" and event.after_value == "99"


def test_adv_14_blank_rationale_rejected() -> None:
    b = _bundle()
    before = b.model_dump_json()
    with pytest.raises(ValueError, match="rationale"):
        apply_override_cascade(
            b, "offer_price_upper", "99", "SYNTHETIC", " \t", "tester", policy_config=_config()
        )
    assert b.model_dump_json() == before


def test_adv_15_auditor_cannot_mutate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AURIC_STORAGE_DIR", str(tmp_path / "api-global"))
    from fastapi.testclient import TestClient

    from app.api.main import create_app

    app = create_app(
        db_path=tmp_path / "api.db",
        crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads",
        exports_root=tmp_path / "exports",
        pack_dir=tmp_path / "absent-official-pack",
    )
    store = AuricStore(tmp_path / "api.db")
    api_bundle = _bundle()
    store.create_deal(api_bundle.deal)
    store.save_revision(api_bundle)
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        payload = {"field_key": "offer_price_upper", "new_value": "99", "reason": "Synthetic review"}
        assert (
            client.post(
                "/api/deals/synthetic/override", json=payload, headers={"X-User-Role": "AUDITOR"}
            ).status_code
            == 403
        )
        payload["reason"] = " "
        assert (
            client.post(
                "/api/deals/synthetic/override", json=payload, headers={"X-User-Role": "REVIEWER"}
            ).status_code
            == 422
        )
    assert store.get_revision("synthetic").model_dump_json() == api_bundle.model_dump_json()
    assert store.list_audit_events("synthetic") == []

    b = _bundle()
    before = b.model_dump_json()
    with pytest.raises(PermissionError, match="AUDITOR"):
        apply_override_cascade(
            b,
            "offer_price_upper",
            "99",
            "SYNTHETIC",
            "correction",
            "tester",
            actor_role="AUDITOR",
            policy_config=_config(),
        )
    assert b.model_dump_json() == before


def test_adv_16_sqlite_triggers_block_all_tampering(tmp_path: Path) -> None:
    b = _bundle()
    store = AuricStore(tmp_path / "synthetic.db")
    store.create_deal(b.deal)
    store.insert_document(b.documents[0])
    store.save_revision(b)
    store.append_audit(
        AuditEvent(
            deal_id="synthetic",
            actor="tester",
            action="DEAL_CREATED",
            target_type="DEAL",
            target_key="synthetic",
            reason="SYNTHETIC DEMO DATA",
        )
    )
    store.add_comment(
        ReviewerComment(
            deal_id="synthetic",
            revision_id=1,
            target_type="DEAL",
            target_key="synthetic",
            author="tester",
            author_role="REVIEWER",
            body="SYNTHETIC DEMO DATA",
        )
    )
    with sqlite3.connect(store.db_path) as conn:
        for table, column in (
            ("audit_events", "reason"),
            ("document_records", "file_name"),
            ("deal_revisions", "bundle_json"),
            ("reviewer_comments", "body"),
        ):
            before = conn.execute(f"SELECT * FROM {table}").fetchall()
            assert len(before) == 1
            for sql in (f"UPDATE {table} SET {column}='tampered'", f"DELETE FROM {table}"):
                with pytest.raises(sqlite3.IntegrityError, match="immutable|append-only"):
                    conn.execute(sql)
                assert conn.execute(f"SELECT * FROM {table}").fetchall() == before


def test_adv_17_snapshot_staleness_fixed_clock() -> None:
    now = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
    for minutes, stale in ((1439, False), (1441, True)):
        b = _bundle()
        doc = b.documents[0]
        doc.doc_type, doc.source_tier = "PUBLIC_SNAPSHOT", 5
        doc.retrieved_at = now - timedelta(minutes=minutes)
        _, errors = reconcile_fields("synthetic", 1, b.fields, b.documents, reference_time=now)
        assert any(e.category == "STALE_MARKET_DATA" for e in errors) is stale
        # Reconciliation reports age; it does not mutate source metadata.
        assert doc.is_stale is False


def test_adv_18_en_hi_conflict_never_auto_selected() -> None:
    b = _bundle()
    en = _field("advertised_price", "700", unit="INR", source_tier=1)
    hi = en.model_copy(deep=True, update={"field_id": "hi", "value": "690", "source_tier": 2})
    hi.citation.doc_id = "hi_doc"
    b.documents.append(
        b.documents[0].model_copy(update={"doc_id": "hi_doc", "language": "hi", "source_tier": 2})
    )
    active, errors = reconcile_fields("synthetic", 1, [en, hi], b.documents)
    assert active[en.field_key].validation_status == "CONFLICT"
    assert not active[en.field_key].is_active
    conflict = next(e for e in errors if e.category == "CONFLICTING_VALUE")
    assert conflict.status == "OPEN" and conflict.selected_value is None
    assert {c["value"] for c in conflict.candidates} == {"700", "690"}


def test_adv_19_unverified_policy_blocks_pass() -> None:
    for unverified_flag in (True, False):
        cfg = _config()
        if unverified_flag:
            cfg["is_verified_policy"] = False
        else:
            cfg["segments"]["MAINBOARD"]["rules"][0]["policy_clause"] = "UNVERIFIED_CLAUSE"
        tests, _, _ = _evaluate(_bundle(), config=cfg)
        assert tests[0].status == "MANUAL_REVIEW"
        assert tests[0].auto_blocked_reason


def test_adv_20_ofs_zero_proceeds_valid() -> None:
    b = _bundle()
    m = _metrics(b)["fresh_issue_size_upper_cr"]
    assert b.deal.offer_structure == "OFS_ONLY"
    assert m.exception_status == "OK" and Decimal(m.result) == Decimal("0")


def test_adv_21_mainboard_sme_live_excel_formulas(tmp_path: Path, synthetic_export_policy: None) -> None:
    for segment in ("MAINBOARD", "SME"):
        b = _bundle(segment)
        _metrics(b)
        path = export_ipo_working_xlsx(b, tmp_path / f"{segment}.xlsx")
        with path.open("rb") as stream:
            wb = openpyxl.load_workbook(stream, data_only=False)
            cells = [c.value for ws in wb for row in ws for c in row]
            assert sum(isinstance(v, str) and v.startswith("=") for v in cells) > 200
            for token in ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?"):
                assert not any(token in str(v) for v in cells)
            wb.close()


def test_adv_22_negative_peer_pe_excluded_from_word_and_metrics(
    tmp_path: Path, synthetic_export_policy: None
) -> None:
    b = _bundle()
    b.peer_rows = [
        PeerCompanyRow(company_name=name, pe_ratio=pe)
        for name, pe in (("Positive A", "20"), ("Positive B", "40"), ("Loss peer", "-90"))
    ]
    assert Decimal(_metrics(b)["peer_median_pe"].result) == Decimal("30")
    doc = Document(export_ic_note_docx(b, tmp_path / "SYNTHETIC.docx"))
    text = " ".join(p.text for p in doc.paragraphs)
    text += " ".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "30.00x" in text


def test_adv_23_auditor_redacts_restricted_strings() -> None:
    b = _bundle()
    b.documents[0].confidentiality = "RESTRICTED"
    secret = "SYNTHETIC_RESTRICTED_SENTINEL"
    b.fields[0].value = b.fields[0].raw_value = secret
    b.fields[0].citation.excerpt = secret
    b.comments = [
        ReviewerComment(
            deal_id="synthetic",
            revision_id=1,
            target_type="FIELD",
            target_key=b.fields[0].field_key,
            author="tester",
            author_role="REVIEWER",
            body=secret,
        )
    ]
    b.audit_events = [
        AuditEvent(
            deal_id="synthetic",
            actor="tester",
            action="FIELD_OVERRIDDEN",
            target_type="FIELD",
            target_key=b.fields[0].field_key,
            before_value=secret,
            after_value=secret,
            reason=secret,
        )
    ]
    before = b.model_dump_json()
    masked = mask_bundle_for_role(b, "AUDITOR")
    assert secret not in masked.model_dump_json()
    assert b.model_dump_json() == before


def test_adv_24_engine_ast_zero_llm_or_network_imports() -> None:
    root = Path(__file__).resolve().parents[1] / "app" / "engine"
    paths = sorted(root.rglob("*.py"))
    assert paths
    forbidden = (
        "openai",
        "anthropic",
        "google",
        "boto3",
        "ollama",
        "httpx",
        "requests",
        "urllib",
        "http",
        "socket",
        "aiohttp",
        "app.llm",
    )
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            names = (
                [n.name for n in node.names]
                if isinstance(node, ast.Import)
                else ([node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            )
            for name in names:
                assert not any(name == p or name.startswith(p + ".") for p in forbidden), (
                    f"{path}:{node.lineno}: forbidden import {name}"
                )
