"""End-to-End FastAPI Integration Tests for AURIC (AUreka 2026 Track UC2).

Verifies:
- Health check, deal CRUD, Synthetic ₹102 -> ₹99 cascade via REST API
- HTTP 422 on blank override/conflict rationale & HTTP 403 on AUDITOR write attempts
- Immutable v1 preservation + /diff response parity
- SME IPO profile switching & export downloads (.xlsx, .docx, .pdf, .csv, .json)
- Real Official Tonbo Pack E2E through FastAPI + headless LibreOffice .xlsx formula audit

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.api.demos import DEFAULT_OFFICIAL_PACK_DIR
from app.api.main import create_app
from app.contracts.schemas import DealBundle
from app.engine.policy import load_policy_config
from app.exports._helpers import normalize_to_cr, resolve_field, to_decimal
from app.exports.excel_exporter import verify_xlsx_with_libreoffice
from app.storage.db import AuricStore


@pytest.fixture()
def api_client(tmp_path: Path) -> TestClient:
    app = create_app(
        db_path=tmp_path / "test_auric.db",
        crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads",
        exports_root=tmp_path / "exports",
    )
    return TestClient(app)


def test_bank_baselines_endpoint(api_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    local_path = tmp_path / "local_baselines.yaml"
    local_path.write_text('bank_capital_defaults:\n  existing_mainboard_pipeline_cr: "2320.25"\n', encoding="utf-8")
    monkeypatch.setenv("AURIC_LOCAL_BASELINES_PATH", str(local_path))
    endpoint = "/api/config/baselines"
    reviewer = api_client.get(endpoint, headers={"X-User-Role": "REVIEWER"})
    analyst = api_client.get(endpoint, headers={"X-User-Role": "ANALYST"})
    auditor = api_client.get(endpoint, headers={"X-User-Role": "AUDITOR"})
    assert reviewer.status_code == analyst.status_code == auditor.status_code == 200
    assert reviewer.headers["cache-control"] == "no-store"
    defaults = reviewer.json()
    assert defaults["existing_mainboard_pipeline_cr"] == "2320.25"
    assert defaults["existing_direct_equity_cme_cr"] == "15.00"
    assert analyst.json() == defaults
    assert auditor.json() == {
        key: value if key == "existing_cme_as_on" else "[MASKED — RESTRICTED]"
        for key, value in defaults.items()
    }


def test_health_and_synthetic_cascade_e2e(api_client: TestClient, tmp_path: Path) -> None:
    h = api_client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # 1. Load Synthetic BharatOptics Cascade Demo
    r = api_client.post("/api/deals/demo/synthetic", headers={"X-User-Role": "REVIEWER"})
    assert r.status_code == 200
    bundle = r.json()
    deal_id = bundle["deal"]["deal_id"]
    assert bundle["deal"]["active_revision"] == 1
    assert any(e["category"] == "CONFLICTING_VALUE" and e["target_key"] == "offer_price_upper" for e in bundle["exceptions"])

    # 2. Blank rationale MUST return HTTP 422
    bad_ovr = api_client.post(
        f"/api/deals/{deal_id}/override",
        headers={"X-User-Role": "REVIEWER"},
        json={
            "field_key": "offer_price_upper",
            "new_value": "99",
            "new_source_file": "Jansatta_Ad_HI.pdf",
            "reason": "   ",
            "actor": "DCM_VP",
        },
    )
    assert bad_ovr.status_code == 422

    # 3. AUDITOR write attempt MUST return HTTP 403
    aud_ovr = api_client.post(
        f"/api/deals/{deal_id}/override",
        headers={"X-User-Role": "AUDITOR"},
        json={
            "field_key": "offer_price_upper",
            "new_value": "99",
            "new_source_file": "Jansatta_Ad_HI.pdf",
            "reason": "Attempted audit write",
            "actor": "Auditor_1",
        },
    )
    assert aud_ovr.status_code == 403

    # 4. Resolve EX-01 conflict -> ₹99 triggers v1 -> v2 cascade & PASS -> FAIL flip!
    conflict = next(e for e in bundle["exceptions"] if e["category"] == "CONFLICTING_VALUE")
    res = api_client.post(
        f"/api/deals/{deal_id}/exceptions/{conflict['exception_id']}/resolve",
        headers={"X-User-Role": "REVIEWER"},
        json={
            "selected_value": "99",
            "selected_source": "Jansatta_Ad_HI.pdf",
            "rationale": "Corrigendum verified against NSE filing",
            "actor": "DCM_VP",
        },
    )
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["bundle"]["deal"]["active_revision"] == 2
    assert any(f["rule_key"] == "RULE_MIN_MCAP_2000CR" and f["to_status"] == "FAIL" for f in res_data["impact"]["flipped_rules"])
    assert "company_profile" in res_data["impact"]["preserved_approved_sections"]

    # 5. Verify v1 remained immutable & /diff shows exact 102 -> 99 changes + v1 audit isolation
    v1 = api_client.get(f"/api/deals/{deal_id}?revision=1").json()
    assert v1["deal"]["active_revision"] == 1
    assert all(ev["version"] <= 1 for ev in v1["audit_events"])
    diff = api_client.get(f"/api/deals/{deal_id}/diff?from_rev=1&to_rev=2").json()
    assert any(
        d["field_key"] == "offer_price_upper"
        and d["from_value"] == "102"
        and d["to_value"] == "99"
        for d in diff["field_diffs"]
    )
    assert any(d["rule_key"] == "RULE_MIN_MCAP_2000CR" and d["to_status"] == "FAIL" for d in diff["policy_diffs"])

    # Historical revision=1 simulation remains eligible (2040 Cr >= 2000 Cr), while v2 is ineligible!
    sim_v1 = api_client.post(
        f"/api/deals/{deal_id}/simulate-bid?revision=1",
        json={"proposed_application_cr": "15.00", "expected_qib_oversubscription_x": "1"},
    )
    assert sim_v1.status_code == 200
    assert sim_v1.json()["is_deal_eligible"] is True

    # 6. Simulate bid on failed v2 deal -> max bid clamped to 0!
    sim = api_client.post(
        f"/api/deals/{deal_id}/simulate-bid",
        json={"proposed_application_cr": "15.00", "expected_qib_oversubscription_x": "1"},
    )
    assert sim.status_code == 200
    assert sim.json()["is_deal_eligible"] is False
    assert sim.json()["max_valid_allotment_cr"] == "0"

    # 7. Reviewer comment (REQ-17) + Section approval + Evidence crop fetch + All exports
    cmt = api_client.post(
        f"/api/deals/{deal_id}/comments",
        headers={"X-User-Role": "REVIEWER"},
        json={"target_type": "SECTION", "target_key": "valuation", "author": "DCM_VP", "body": "Verify corrigendum impact."},
    )
    assert cmt.status_code == 200

    crop_r = api_client.get(f"/api/deals/{deal_id}/crops/jansatta_hi_p1.png")
    assert crop_r.status_code == 200
    assert crop_r.headers["content-type"] == "image/png"

    for ep in ("xlsx", "docx", "exceptions.csv", "audit.csv", "audit.json"):
        er = api_client.get(f"/api/deals/{deal_id}/export/{ep}")
        assert er.status_code == 200
        assert len(er.content) > 50


def test_sme_profile_and_unseen_snapshot_upload(api_client: TestClient) -> None:
    r = api_client.post("/api/deals/demo/sme", headers={"X-User-Role": "REVIEWER"})
    assert r.status_code == 200
    bundle = r.json()
    deal_id = bundle["deal"]["deal_id"]
    assert bundle["deal"]["segment"] == "SME"
    rule_keys = {p["rule_key"] for p in bundle["compliance_tests"]}
    assert "RULE_SME_INTERNAL_LIMIT_1_5PCT_NW" in rule_keys
    assert "RULE_MIN_MCAP_2000CR" not in rule_keys

    # Upload an unseen stale public snapshot JSON live
    snap_bytes = json.dumps({"gmp_inr": "45", "subscription_overall_x": "18.5"}).encode("utf-8")
    up = api_client.post(
        f"/api/deals/{deal_id}/documents",
        headers={"X-User-Role": "ANALYST"},
        files={"file": ("investorgain_snapshot.json", snap_bytes, "application/json")},
        data={
            "doc_type": "PUBLIC_SNAPSHOT",
            "source_tier": "5",
            "confidentiality": "PUBLIC",
            "language": "en",
            "version_or_date": "2026-11-01",
            "source_owner": "InvestorGain Snapshot",
            "retrieved_at": "2026-11-01T08:00:00Z",
        },
    )
    assert up.status_code == 200
    up_bundle = up.json()
    assert up_bundle["deal"]["active_revision"] == 2
    assert any(e["category"] == "STALE_MARKET_DATA" for e in up_bundle["exceptions"])


@pytest.mark.skipif(not DEFAULT_OFFICIAL_PACK_DIR.exists(), reason="Official AU Bank Tonbo pack not present")
def test_real_tonbo_official_pack_e2e_and_libreoffice_export(api_client: TestClient, tmp_path: Path) -> None:
    r = api_client.post("/api/deals/demo/tonbo", headers={"X-User-Role": "REVIEWER"})
    assert r.status_code == 200
    bundle = r.json()
    deal_id = bundle["deal"]["deal_id"]
    assert bundle["deal"]["symbol"] == "TONBO"
    assert len(bundle["anchor_rows"]) == 43
    assert len(bundle["ic_sections"]) == 10

    # Export real Tonbo Excel & verify via headless LibreOffice with exact numeric oracle!
    xl_resp = api_client.get(f"/api/deals/{deal_id}/export/xlsx")
    assert xl_resp.status_code == 200
    out_xl = tmp_path / "tonbo_live_e2e.xlsx"
    out_xl.write_bytes(xl_resp.content)
    baselines = load_policy_config()["bank_capital_defaults"]
    deal_bundle = DealBundle.model_validate(bundle)

    def baseline_cr(key: str) -> Decimal:
        field = resolve_field(deal_bundle, key)
        if field is not None:
            value = normalize_to_cr(to_decimal(field.value), field.unit)
            if value is not None:
                return value
        return Decimal(baselines[key])

    paid_up = baseline_cr("paid_up_capital_and_reserves_cr")
    pipelines = baseline_cr("existing_mainboard_pipeline_cr") + baseline_cr("existing_sme_pipeline_cr")
    total_cme = baseline_cr("existing_cme_total_cr") + pipelines
    direct_cme = baseline_cr("existing_direct_equity_cme_cr") + pipelines
    total_headroom = paid_up * Decimal("0.40") - total_cme - Decimal("595")
    tonbo_expected = {
        "Valuation!D13": "0.091",
        "Valuation!D14": "852.09222",
        "Valuation!D16": "4009.747",
        "Valuation!D20": "4087.179",
        "Limits!C19": "21",
        "Limits!F6": str(total_cme),
        "Limits!J6": str(total_headroom),
        "Limits!F7": str(direct_cme),
        "Limits!J7": str(paid_up * Decimal("0.20") - direct_cme - Decimal("595")),
    }
    lo = verify_xlsx_with_libreoffice(out_xl, expected_values=tonbo_expected)
    assert lo["formula_count"] >= 200
    if lo["libreoffice_available"]:
        assert lo["verified"] is True, f"LibreOffice Excel errors: {lo}"

    # Verify Tonbo hygiene exceptions carry full detailed findings (not blank!)
    hyg = [e for e in bundle["exceptions"] if e["target_key"].startswith("legacy_sample:")]
    assert len(hyg) >= 4
    assert all(len(e["summary"]) > 45 for e in hyg)

    # Export real Tonbo Word + PDF IC Note and verify key reconciled figures!
    docx_resp = api_client.get(f"/api/deals/{deal_id}/export/docx")
    assert docx_resp.status_code == 200
    assert len(docx_resp.content) > 10_000
    out_docx = tmp_path / "tonbo_live_e2e.docx"
    out_docx.write_bytes(docx_resp.content)
    doc = Document(out_docx)
    doc_txt = "\n".join(
        [p.text for p in doc.paragraphs]
        + [c.text for t in doc.tables for row in t.rows for c in row.cells]
    )
    assert "852.09 Cr" in doc_txt
    assert "21 shares" in doc_txt
    assert "18.58%" in doc_txt and "14.56%" in doc_txt
    assert f"{total_cme:,.2f}" in doc_txt and f"{total_headroom:,.2f}" in doc_txt

    if lo["libreoffice_available"]:
        pdf_resp = api_client.get(f"/api/deals/{deal_id}/export/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")


def test_rbac_auditor_non_escalation_restricted_zero_leak_and_non_field_resolve(tmp_path: Path) -> None:
    """Verify P0-7 RBAC hardening, non-field exception resolution, upload preservation, and DB triggers."""
    db_path = tmp_path / "rbac_test.db"
    crops_root = tmp_path / "crops"
    uploads_root = tmp_path / "uploads"
    exports_root = tmp_path / "exports"
    app = create_app(
        db_path=db_path,
        crops_root=crops_root,
        uploads_root=uploads_root,
        exports_root=exports_root,
    )
    client = TestClient(app)

    # 1. AUDITOR cannot call POST /api/deals/demo/{tonbo,synthetic,sme} -> HTTP 403
    for ep in ("tonbo", "synthetic", "sme"):
        resp = client.post(f"/api/deals/demo/{ep}", headers={"X-User-Role": "AUDITOR"})
        assert resp.status_code == 403, f"Expected 403 for AUDITOR on /demo/{ep}, got {resp.status_code}"

    # 2. Create synthetic BharatOptics deal as REVIEWER, override RESTRICTED CME field -> v2
    bundle = client.post("/api/deals/demo/synthetic", headers={"X-User-Role": "REVIEWER"}).json()
    deal_id = bundle["deal"]["deal_id"]
    ovr = client.post(
        f"/api/deals/{deal_id}/override",
        headers={"X-User-Role": "REVIEWER"},
        json={
            "field_key": "cme_existing_exposure_cr",
            "new_value": "951.23",
            "new_source_file": "CME_Summary.pptx",
            "reason": "Confirmed updated CME 951.23 Cr from Treasury desk",
            "actor": "DCM_VP",
        },
    )
    assert ovr.status_code == 200

    # 3. AUDITOR ?role=REVIEWER query param MUST NOT escalate privilege!
    aud_json_resp = client.get(
        f"/api/deals/{deal_id}/export/audit.json?role=REVIEWER",
        headers={"X-User-Role": "AUDITOR"},
    )
    assert aud_json_resp.status_code == 200
    aud_payload = aud_json_resp.json()
    assert aud_payload["export_role"] == "AUDITOR"
    aud_json_text = aud_json_resp.text
    for secret in ("880.00", "951.23", "17.00"):
        assert secret not in aud_json_text, f"Secret '{secret}' leaked in AUDITOR audit.json!"

    # Check AUDITOR /diff, /export/audit.csv, /export/exceptions.csv, /simulate-bid -> ZERO leaks!
    aud_diff = client.get(
        f"/api/deals/{deal_id}/diff?from_rev=1&to_rev=2",
        headers={"X-User-Role": "AUDITOR"},
    )
    assert aud_diff.status_code == 200
    for secret in ("880.00", "951.23"):
        assert secret not in aud_diff.text

    aud_sim = client.post(
        f"/api/deals/{deal_id}/simulate-bid",
        headers={"X-User-Role": "AUDITOR"},
        json={"proposed_application_cr": "15.00", "expected_qib_oversubscription_x": "1"},
    )
    assert aud_sim.status_code == 200
    assert aud_sim.json()["mainboard_or_sme_headroom_before_cr"] == "[MASKED — RESTRICTED]"
    assert aud_sim.json()["max_valid_application_cr"] == "[MASKED — RESTRICTED]"

    # Historical v1 export via ?revision=1 returns ONLY v1 audit events
    v1_aud_resp = client.get(
        f"/api/deals/{deal_id}/export/audit.json?revision=1",
        headers={"X-User-Role": "REVIEWER"},
    )
    assert v1_aud_resp.status_code == 200
    assert all(ev["version"] <= 1 for ev in v1_aud_resp.json()["audit_events"])

    # 4. AUDITOR blocked (HTTP 403) from restricted/internal-redacted crops, allowed on PUBLIC crops
    restricted_crop = crops_root / deal_id / "inv_policy_scan_p1.png"
    restricted_crop.parent.mkdir(parents=True, exist_ok=True)
    restricted_crop.write_bytes(b"\x89PNG\r\n\x1a\n")
    c_forbid = client.get(
        f"/api/deals/{deal_id}/crops/inv_policy_scan_p1.png",
        headers={"X-User-Role": "AUDITOR"},
    )
    assert c_forbid.status_code == 403
    c_pub = client.get(
        f"/api/deals/{deal_id}/crops/jansatta_hi_p1.png",
        headers={"X-User-Role": "AUDITOR"},
    )
    assert c_pub.status_code == 200

    # 5. Non-field exception resolve (STALE_MARKET_DATA) MUST NOT mint a bogus field!
    v2_bundle = client.get(f"/api/deals/{deal_id}", headers={"X-User-Role": "REVIEWER"}).json()
    field_count_before = len(v2_bundle["fields"])
    stale_exc = next(e for e in v2_bundle["exceptions"] if e["category"] == "STALE_MARKET_DATA")
    res_stale = client.post(
        f"/api/deals/{deal_id}/exceptions/{stale_exc['exception_id']}/resolve",
        headers={"X-User-Role": "REVIEWER"},
        json={
            "selected_value": "ACKNOWLEDGED_STALE",
            "selected_source": "DCM Review",
            "rationale": "Confirmed snapshot is non-reliant market context only",
            "actor": "DCM_VP",
        },
    )
    assert res_stale.status_code == 200
    v3_bundle = res_stale.json()["bundle"]
    assert v3_bundle["deal"]["active_revision"] == 3
    assert len(v3_bundle["fields"]) == field_count_before
    assert not any(f["field_key"] == stale_exc["target_key"] for f in v3_bundle["fields"])
    assert any(
        e["exception_id"] == stale_exc["exception_id"] and e["status"] == "RESOLVED"
        for e in v3_bundle["exceptions"]
    )

    # 6. Upload validation (422), non-overwrite on disk, version_or_date/source_owner, and state preservation
    bad_up = client.post(
        f"/api/deals/{deal_id}/documents",
        headers={"X-User-Role": "REVIEWER"},
        files={"file": ("snap.json", b'{"gmp_inr": "10"}', "application/json")},
        data={"doc_type": "BOGUS_TYPE", "source_tier": "5", "confidentiality": "PUBLIC"},
    )
    assert bad_up.status_code == 422

    bad_cmt = client.post(
        f"/api/deals/{deal_id}/comments",
        headers={"X-User-Role": "REVIEWER"},
        json={"target_type": "INVALID_TARGET", "target_key": "k", "author": "VP", "body": "Test"},
    )
    assert bad_cmt.status_code == 422

    up1 = client.post(
        f"/api/deals/{deal_id}/documents",
        headers={"X-User-Role": "REVIEWER"},
        files={"file": ("same_name.json", b'{"gmp_inr": "12"}', "application/json")},
        data={
            "doc_type": "PUBLIC_SNAPSHOT",
            "source_tier": "5",
            "confidentiality": "PUBLIC",
            "version_or_date": "2026-10-18",
            "source_owner": "Custom Portal Feed",
        },
    )
    assert up1.status_code == 200
    up1_b = up1.json()
    latest_doc = up1_b["documents"][-1]
    assert latest_doc["version_or_date"] == "2026-10-18"
    assert latest_doc["source_owner"] == "Custom Portal Feed"
    # Prior RESOLVED stale exception and pre-approved untouched company_profile section preserved!
    assert any(
        e["exception_id"] == stale_exc["exception_id"] and e["status"] == "RESOLVED"
        for e in up1_b["exceptions"]
    )
    assert any(
        s["section_key"] == "company_profile" and s["reviewer_status"] == "APPROVED"
        for s in up1_b["ic_sections"]
    )

    # Second upload with SAME filename but different content does NOT overwrite first file on disk
    up2 = client.post(
        f"/api/deals/{deal_id}/documents",
        headers={"X-User-Role": "REVIEWER"},
        files={"file": ("same_name.json", b'{"gmp_inr": "14"}', "application/json")},
        data={"doc_type": "PUBLIC_SNAPSHOT", "source_tier": "5", "confidentiality": "PUBLIC"},
    )
    assert up2.status_code == 200
    uploaded_files = list((uploads_root / deal_id).glob("*same_name.json"))
    assert len(uploaded_files) == 2

    # 7. DB-level immutability triggers on reviewer_comments forbid UPDATE and DELETE
    cmt_ok = client.post(
        f"/api/deals/{deal_id}/comments",
        headers={"X-User-Role": "REVIEWER"},
        json={"target_type": "DEAL", "target_key": deal_id, "author": "DCM_VP", "body": "Immutable comment"},
    )
    assert cmt_ok.status_code == 200
    store = AuricStore(db_path)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with store._connect() as conn:
            conn.execute("UPDATE reviewer_comments SET body = 'tampered' WHERE deal_id = ?", (deal_id,))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with store._connect() as conn:
            conn.execute("DELETE FROM reviewer_comments WHERE deal_id = ?", (deal_id,))

