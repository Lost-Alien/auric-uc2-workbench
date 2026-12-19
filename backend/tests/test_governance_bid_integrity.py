"""P14 regressions using SYNTHETIC DEMO DATA. Copyright (c) Dev Kumar Sharma."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from runpy import run_path

import pypdfium2 as pdfium
import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.api.main import create_app
from app.contracts.schemas import (
    BidSimulationRequest,
    DealBundle,
    DealSummary,
    ExceptionRecord,
    ExtractedFieldRecord,
    SourceCitation,
)
from app.engine.policy import simulate_bid
from app.exports._helpers import locate_soffice
from app.exports.excel_exporter import verify_xlsx_with_libreoffice
from app.storage.db import AuricStore

pytest_plugins = ["test_parser_hardening"]
numeric_token_on_page = run_path(
    str(Path(__file__).resolve().parents[2] / "eval" / "run_multi_ipo_benchmark.py")
)["numeric_token_on_page"]

BID = {"proposed_application_cr": "15", "expected_qib_oversubscription_x": "1"}
REVIEWER = {"X-User-Role": "REVIEWER"}
ANALYST = {"X-User-Role": "ANALYST"}
CONFLICT_NOTICE = (
    "BLOCKED PENDING REVIEW: Unresolved source conflict on 'offer_price_upper' "
    "must be resolved by a REVIEWER before bid sizing."
)


@pytest.fixture
def bharatoptics(tmp_path):
    with TestClient(create_app(
        db_path=tmp_path / "governance.db",
        crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads",
        exports_root=tmp_path / "exports",
    )) as client:
        response = client.post("/api/deals/demo/synthetic", headers=REVIEWER)
        assert response.status_code == 200, response.text
        bundle = DealBundle.model_validate(response.json())
        yield client, f"/api/deals/{bundle.deal.deal_id}", bundle


def _resolve_url(url, bundle):
    conflict = next(exc for exc in bundle.exceptions if exc.category == "CONFLICTING_VALUE")
    return f"{url}/exceptions/{conflict.exception_id}/resolve"


def _docx_rows(content):
    doc = Document(BytesIO(content))
    return {
        cells[0].text: cells[1].text
        for table in doc.tables for row in table.rows
        if len(cells := row.cells) >= 2
    }


def _limits_cells(workbook):
    return {row[4].value: row[7] for row in workbook["Limits"].iter_rows() if row[4].value}


def _pdf_text(content):
    with pdfium.PdfDocument(content) as document:
        text = []
        for page in document:
            text_page = page.get_textpage()
            try:
                text.append(text_page.get_text_range())
            finally:
                text_page.close()
                page.close()
    return " ".join(" ".join(text).split())


def test_open_price_conflict_blocks_bid_and_exports(bharatoptics, tmp_path):
    client, url, _ = bharatoptics
    for request in (BID, {**BID, "offer_price_override": "102"}):
        response = client.post(f"{url}/simulate-bid", headers=ANALYST, json=request)
        assert response.status_code == 200, response.text
        sim = response.json()
        assert sim["is_deal_eligible"] is False
        assert sim["max_valid_allotment_cr"] == sim["max_valid_application_cr"] == "0"
        assert sim["lot_floored_allotment_shares"] == 0
        assert CONFLICT_NOTICE in sim["blocking_reasons"]

    response = client.get(f"{url}/export/xlsx")
    assert response.status_code == 200, response.text
    with BytesIO(response.content) as buffer:
        workbook = load_workbook(buffer)
        limits = _limits_cells(workbook)
        assert limits["Simulator Eligible"].value == "BLOCKED PENDING REVIEW"
        assert limits["Max Compliant Allotment (Cr)"].value == 0
        assert limits["Max Compliant Application (Cr)"].value == 0
        assert CONFLICT_NOTICE in limits["Blocking Reasons"].value
        if locate_soffice():
            path = tmp_path / "blocked.xlsx"
            path.write_bytes(response.content)
            oracle = {
                f"Limits!{limits[label].coordinate}": sim[key]
                for label, key in (
                    ("Max Compliant Allotment (Cr)", "max_valid_allotment_cr"),
                    ("Max Compliant Application (Cr)", "max_valid_application_cr"),
                )
            }
            report = verify_xlsx_with_libreoffice(path, oracle)
            assert report["verified"], report
        workbook.close()

    response = client.get(f"{url}/export/docx")
    assert response.status_code == 200, response.text
    rows = _docx_rows(response.content)
    assert "BLOCKED PENDING REVIEW" in rows["Deal Policy Eligibility Status"]
    assert rows["Max Compliant Allotment / Application Headroom"].count("0.00") == 2


@pytest.mark.parametrize(
    "key", [
        "offer_price_upper", "offer_price_lower", "post_issue_shares", "min_bid_lot_shares",
        "lot_size", "net_worth_cr", "paid_up_capital_and_reserves_cr", "cme_existing_exposure_cr",
        "existing_cme_total_cr", "existing_direct_equity_cme_cr", "existing_mainboard_pipeline_cr",
        "existing_sme_pipeline_cr", "existing_industry_group_allotment_cr", "existing_au_shares",
    ],
)
@pytest.mark.parametrize("conflict_source", ["field", "exception"])
def test_each_material_conflict_blocks_engine(key, conflict_source):
    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA")
    upper = ExtractedFieldRecord(
        deal_id=deal.deal_id, field_key="offer_price_upper", field_name="Upper Offer Price",
        value="102", unit="INR", category="issue",
        citation=SourceCitation(doc_id="synthetic", file_name="SYNTHETIC DEMO DATA.pdf", section="Offer"),
    )
    fields = {"offer_price_upper": upper, "post_issue_shares": upper.model_copy(update={
        "field_key": "post_issue_shares", "value": "200000000", "unit": "SHARES",
    })}
    request = BidSimulationRequest(**BID)
    assert Decimal(simulate_bid(deal, fields, [], [], request).max_valid_allotment_cr) > 0
    exceptions = []
    if conflict_source == "field":
        fields[key] = upper.model_copy(update={"field_key": key, "validation_status": "CONFLICT", "is_active": False})
    else:
        exceptions.append(ExceptionRecord(
            deal_id=deal.deal_id, category="CONFLICTING_VALUE", severity="HIGH",
            target_key=key, summary="Disputed synthetic sizing input", status="OPEN",
        ))
    sim = simulate_bid(deal, fields, [], [], request, exceptions=exceptions)
    assert not sim.is_deal_eligible
    assert sim.max_valid_allotment_cr == sim.max_valid_application_cr == "0"
    assert any(f"Unresolved source conflict on '{key}'" in reason for reason in sim.blocking_reasons)


@pytest.mark.parametrize("source_by_id", [False, True])
def test_price_resolution_binds_jansatta_citation(bharatoptics, source_by_id):
    client, url, original = bharatoptics
    selected = next(f for f in original.fields if f.field_key == "offer_price_upper" and f.value == "99")
    payload = {
        "selected_value": "99", "selected_source": "  jansatta_ad_hi.PDF ",
        "rationale": "Reviewer verified the corrigendum.",
    }
    if source_by_id:
        payload.update(selected_field_id=selected.field_id, selected_source="Human Selection")
        wrong = client.post(_resolve_url(url, original), headers=REVIEWER, json={**payload, "selected_value": "102"})
        assert wrong.status_code == 422

    response = client.post(_resolve_url(url, original), headers=REVIEWER, json=payload)
    assert response.status_code == 200, response.text
    resolved = DealBundle.model_validate(response.json()["bundle"])
    assert resolved.deal.active_revision == 2
    winner, = [f for f in resolved.fields if f.field_key == "offer_price_upper" and f.is_active]
    assert winner.value == "99" and winner.original_field_id == selected.field_id
    assert winner.citation == selected.citation
    assert winner.source_tier == selected.source_tier
    assert winner.citation.crop_image_path and winner.citation.crop_image_path.endswith("jansatta_hi_p1.png")
    assert payload["rationale"] in winner.caveat
    prior = DealBundle.model_validate(client.get(f"{url}?revision=1").json())
    assert prior.fields == original.fields
    assert prior.exceptions == original.exceptions
    sim = client.post(f"{url}/simulate-bid", json=BID).json()
    assert sim["offer_price_used"] == "99"
    assert CONFLICT_NOTICE not in sim["blocking_reasons"]
    assert not sim["is_deal_eligible"] and any("RULE_MIN_MCAP_2000CR" in r for r in sim["blocking_reasons"])

    response = client.get(f"{url}/export/xlsx")
    assert response.status_code == 200, response.text
    workbook = load_workbook(BytesIO(response.content))
    lineage = next(row for row in workbook["Lineage"].values if row[0] == winner.field_id)
    assert lineage[6:10] == (selected.citation.doc_id, "Jansatta_Ad_HI.pdf", 1, selected.citation.section)
    assert lineage[12] == selected.citation.excerpt
    assert _limits_cells(workbook)["Max Compliant Allotment (Cr)"].value == 0
    workbook.close()

    response = client.get(f"{url}/export/docx")
    assert response.status_code == 200, response.text
    price = _docx_rows(response.content)["Price Band (per Equity Share)"]
    assert "Jansatta_Ad_HI.pdf" in price.split("Upper: ")[-1]
    assert "FE_PriceBand_EN.pdf" not in price.split("Upper: ")[-1]
    assert any(selected.citation.excerpt in p.text for p in Document(BytesIO(response.content)).paragraphs)


@pytest.mark.skipif(locate_soffice() is None, reason="LibreOffice required for PDF export")
def test_pdf_renders_conflict_and_resolved_price_citation(bharatoptics):
    client, url, original = bharatoptics
    before = client.get(f"{url}/export/pdf")
    assert before.status_code == 200, before.text
    assert "BLOCKED PENDING REVIEW" in _pdf_text(before.content)
    response = client.post(_resolve_url(url, original), headers=REVIEWER, json={
        "selected_value": "99", "selected_source": "Jansatta_Ad_HI.pdf", "rationale": "Verified corrigendum.",
    })
    assert response.status_code == 200, response.text
    after = client.get(f"{url}/export/pdf")
    assert after.status_code == 200, after.text
    text = _pdf_text(after.content)
    assert "Jansatta_Ad_HI.pdf" in text
    assert "Revised Price Band: Rs. 95 to Rs. 99 per share (Jansatta)" in text
    assert "BLOCKED PENDING REVIEW" not in text


def test_reviewer_only_resolution_and_signoff(bharatoptics):
    client, url, original = bharatoptics
    resolution = {"selected_value": "102", "selected_source": "FE_PriceBand_EN.pdf", "rationale": "Verified ad."}
    assert client.post(_resolve_url(url, original), json=resolution).status_code == 403
    assert client.post(_resolve_url(url, original), headers=ANALYST, json=resolution).status_code == 403
    assert client.post(f"{url}/override", headers=ANALYST, json={
        "field_key": "offer_price_upper", "new_value": "102", "reason": "Attempt to override disputed price.",
    }).status_code == 403
    assert client.post(_resolve_url(url, original), headers=REVIEWER, json=resolution).status_code == 200

    status_url = f"{url}/sections/{original.ic_sections[0].section_key}/status"
    for status in ("APPROVED", "REJECTED"):
        request = {"status": status, "reason": "Reviewed section."}
        assert client.post(status_url, headers=ANALYST, json=request).status_code == 403
        response = client.post(status_url, headers=REVIEWER, json=request)
        assert response.status_code == 200, response.text
        assert response.json()["ic_sections"][0]["reviewer_status"] == status
    response = client.post(f"{url}/simulate-bid", headers=ANALYST, json=BID)
    assert response.status_code == 200, response.text
    assert response.json()["is_deal_eligible"]
    assert Decimal(response.json()["max_valid_allotment_cr"]) > 0
    workbook = load_workbook(BytesIO(client.get(f"{url}/export/xlsx").content))
    assert Decimal(str(_limits_cells(workbook)["Max Compliant Allotment (Cr)"].value)) == Decimal(
        response.json()["max_valid_allotment_cr"]
    )
    workbook.close()


def test_stored_conflict_blocks_exports_even_after_unrelated_analyst_upload(bharatoptics, tmp_path):
    client, url, original = bharatoptics
    # Emulate a legacy revision with one surviving price candidate and an unresolved finding.
    original.deal.active_revision = 2
    original.fields = [
        f.model_copy(update={"value": "invalid"}) if f.field_key == "expected_qib_oversubscription_x" else f
        for f in original.fields
        if not (f.field_key == "offer_price_upper" and f.value == "99")
    ]
    AuricStore(tmp_path / "governance.db").save_revision(original)
    for endpoint in ("simulate-bid", "export/docx"):
        response = client.post(f"{url}/{endpoint}", json=BID) if endpoint == "simulate-bid" else client.get(f"{url}/{endpoint}")
        assert response.status_code == 200, response.text
        if endpoint == "simulate-bid":
            assert CONFLICT_NOTICE in response.json()["blocking_reasons"]
        else:
            assert "BLOCKED PENDING REVIEW" in _docx_rows(response.content)["Deal Policy Eligibility Status"]
    response = client.post(
        f"{url}/documents", headers=ANALYST,
        files={"file": ("snapshot.json", b'{"subscription_overall_x":"18.5"}', "application/json")},
        data={"doc_type": "PUBLIC_SNAPSHOT", "source_tier": "5", "confidentiality": "PUBLIC"},
    )
    assert response.status_code == 200, response.text
    assert CONFLICT_NOTICE in client.post(f"{url}/simulate-bid", json=BID).json()["blocking_reasons"]


@pytest.fixture(scope="module")
def validation_endpoint(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("bid-validation")
    with TestClient(create_app(
        db_path=tmp_path / "test.db", crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads", exports_root=tmp_path / "exports",
    )) as client:
        response = client.post("/api/deals", headers=ANALYST, json={"issuer_name": "SYNTHETIC DEMO DATA"})
        assert response.status_code == 200, response.text
        yield client, f"/api/deals/{response.json()['deal']['deal_id']}/simulate-bid"


@pytest.mark.parametrize(("key", "value"), [
    ("proposed_application_cr", "0"), ("proposed_application_cr", "-1"), ("proposed_application_cr", "NaN"),
    ("expected_qib_oversubscription_x", "0"), ("expected_qib_oversubscription_x", "-5"),
    ("expected_qib_oversubscription_x", "abc"), ("expected_qib_oversubscription_x", "Infinity"),
    ("offer_price_override", "-1"), ("offer_price_override", "NaN"),
    ("existing_au_shares", -1), ("existing_au_shares", 1.5), ("existing_au_shares", True),
    ("existing_industry_group_allotment_cr", "bad"), ("existing_mainboard_pipeline_cr", "-10"),
    ("existing_direct_equity_cme_cr", "sNaN"), ("existing_sme_pipeline_cr", "bad"),
])
def test_invalid_bid_values_rejected_by_api_and_engine(validation_endpoint, key, value):
    client, url = validation_endpoint
    response = client.post(url, json={**BID, key: value})
    assert response.status_code == 422, response.text
    assert key in str(response.json()["detail"])

    request_key = "existing_equity_portfolio_cr" if key == "existing_direct_equity_cme_cr" else key
    request = BidSimulationRequest(**BID).model_copy(update={request_key: value})
    with pytest.raises(ValueError, match=key):
        simulate_bid(DealSummary(issuer_name="SYNTHETIC DEMO DATA"), {}, [], [], request)


def test_missing_bid_multiple_and_decimal_overflow_return_422(validation_endpoint):
    client, url = validation_endpoint
    response = client.post(url, json={"proposed_application_cr": "15"})
    assert response.status_code == 422
    assert "expected_qib_oversubscription_x" in response.text
    response = client.post(url, json={**BID, "expected_qib_oversubscription_x": "1e-1000000"})
    assert response.status_code == 422
    assert "decimal calculation range" in response.text


def test_unknown_optional_exposures_are_flagged():
    request = BidSimulationRequest(**BID).model_copy(update={
        "existing_industry_group_allotment_cr": None,
        "existing_mainboard_pipeline_cr": None,
        "existing_equity_portfolio_cr": "",
        "existing_sme_pipeline_cr": None,
        "offer_price_override": " ",
    })
    sim = simulate_bid(DealSummary(issuer_name="SYNTHETIC DEMO DATA"), {}, [], [], request)
    for key in (
        "existing_industry_group_allotment_cr", "existing_mainboard_pipeline_cr",
        "existing_direct_equity_cme_cr", "existing_sme_pipeline_cr",
    ):
        assert any("MANUAL_REVIEW" in reason and key in reason for reason in sim.blocking_reasons)
    assert not sim.industry_group_pass
    assert sim.industry_group_post_allotment_cr == "UNAVAILABLE"


@pytest.mark.parametrize("split_pages", [False, True])
def test_derived_total_debt_uses_both_disclosed_tokens(parse_pages, split_pages):
    header = "Particulars As at March 31, 2026 2025"
    pages = {4: (
        f"RESTATED BALANCE SHEET\n(Rs. in lakhs)\n{header}\n"
        "Non - Current Liabilities\nBorrowings 1,650.62 789.17\nCurrent Liabilities\n"
    )}
    second_page = 5 if split_pages else 4
    second_row = "Borrowings 7,083.28 7,688.26"
    if split_pages:
        pages[5] = f"{header}\nFinancial liabilities\n{second_row}"
    else:
        pages[4] += second_row
    fields, _ = parse_pages(pages, {"summary_financials": (4, second_page)})
    debt = fields["total_debt_fy26"]
    assert Decimal(debt.value) == (Decimal("1650.62") + Decimal("7083.28")) / Decimal("100")
    assert debt.raw_value == "1,650.62 + 7,083.28"
    assert debt.caveat.startswith(
        f"[CALCULATED] Sum of Non-Current Borrowings (1,650.62, p.4) + Current Borrowings (7,083.28, p.{second_page})"
    )
    assert debt.citation.excerpt == "Borrowings 1,650.62 789.17"
    page_texts = {(debt.citation.doc_id, page): value for page, value in pages.items()}
    assert numeric_token_on_page(debt, pages[4], page_texts)
    missing = pages[second_page].replace(second_row, "Borrowings 7,083.29 7,688.26")
    page_texts[(debt.citation.doc_id, second_page)] = missing
    assert not numeric_token_on_page(debt, missing if not split_pages else pages[4], page_texts)


def test_pre_bid_headroom_computed_and_masked_for_auditor():
    from app.engine.policy import evaluate_policy
    from app.exports._helpers import MASKED_PLACEHOLDER
    from app.exports.audit_exporter import mask_bundle_for_role

    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA")
    base_field = ExtractedFieldRecord(
        deal_id=deal.deal_id, field_key="offer_price_upper", field_name="Upper Offer Price",
        value="100", unit="INR", category="issue",
        citation=SourceCitation(doc_id="syn", file_name="SYNTHETIC.pdf", section="Offer"),
    )
    active = {
        "offer_price_upper": base_field,
        "post_issue_shares": base_field.model_copy(update={
            "field_key": "post_issue_shares", "value": "200000000", "unit": "SHARES",
        }),
        "existing_industry_group_allotment_cr": base_field.model_copy(update={
            "field_key": "existing_industry_group_allotment_cr", "value": "17.00", "unit": "INR_CR",
        }),
    }
    req = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_industry_group_allotment_cr="17.00",
        existing_mainboard_pipeline_cr="2300.00",
        existing_equity_portfolio_cr="15.00",
        existing_sme_pipeline_cr="0",
    )
    tests, _, _ = evaluate_policy(deal, active, [], bid_request=req)
    by_key = {t.rule_key: t for t in tests}

    # Verify exact Decimal pre_bid_headroom = limit_amount - current_utilisation (both zero and non-zero).
    mb_total = by_key["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"]
    assert Decimal(mb_total.current_utilisation) == Decimal("2300.00")
    assert Decimal(mb_total.pre_bid_headroom) == Decimal(mb_total.limit_amount) - Decimal("2300.00")
    assert Decimal(mb_total.headroom) == Decimal(mb_total.pre_bid_headroom) - Decimal("15.00")

    cme_agg = by_key["RULE_REG_TOTAL_CME_40PCT"]
    assert Decimal(cme_agg.current_utilisation) > 0
    assert Decimal(cme_agg.pre_bid_headroom) == Decimal(cme_agg.limit_amount) - Decimal(cme_agg.current_utilisation)

    grp = by_key["RULE_INDUSTRY_GROUP_50CR"]
    assert Decimal(grp.pre_bid_headroom) == Decimal("33.00")
    assert Decimal(grp.headroom) == Decimal("18.00")

    # AUDITOR masking MUST redact pre_bid_headroom on restricted bank-baseline rules.
    bundle = DealBundle(deal=deal, fields=list(active.values()), compliance_tests=tests)
    masked = mask_bundle_for_role(bundle, "AUDITOR")
    masked_by_key = {t.rule_key: t for t in masked.compliance_tests}
    assert masked_by_key["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"].pre_bid_headroom == MASKED_PLACEHOLDER
    assert masked_by_key["RULE_REG_TOTAL_CME_40PCT"].pre_bid_headroom == MASKED_PLACEHOLDER
    assert masked_by_key["RULE_INDUSTRY_GROUP_50CR"].pre_bid_headroom == MASKED_PLACEHOLDER
