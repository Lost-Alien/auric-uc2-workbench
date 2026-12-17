"""P9 regressions with SYNTHETIC DEMO DATA only.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

import ast
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import main as api
from app.contracts.schemas import (
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    SourceCitation,
)
from app.engine import cascade
from app.extraction.pipeline import draft_ic_sections
from app.ingestion.traceability import extract_cited_pdf_page_texts, verify_bundle_traceability
from app.llm.provider import OfflineMockProvider


def _text_pdf(*pages: str) -> bytes:
    page_ids = " ".join(f"{index} 0 R" for index in range(4, 4 + 2 * len(pages), 2))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{page_ids}] /Count {len(pages)} >>".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index, text in enumerate(pages):
        content_id = 5 + index * 2
        stream = "\n".join(f"({line}) Tj T*" for line in text.splitlines())
        stream = f"BT /F1 12 Tf 40 750 Td 16 TL\n{stream}\nET".encode("ascii")
        objects.append(
            ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
             f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>").encode("ascii")
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream")
    pdf = bytearray(b"%PDF-1.4\n")
    entries = ["0000000000 65535 f \n"]
    for index, obj in enumerate(objects, 1):
        entries.append(f"{len(pdf):010d} 00000 n \n")
        pdf.extend(f"{index} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(entries)}\n{''.join(entries)}trailer\n".encode("ascii"))
    pdf.extend(f"<< /Size {len(entries)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(api, "build_llm_provider", OfflineMockProvider)
    return TestClient(api.create_app(
        db_path=tmp_path / "test.db",
        crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads",
        exports_root=tmp_path / "exports",
    ))


def _new_deal(client: TestClient, segment: str = "MAINBOARD") -> str:
    response = client.post("/api/deals", json={"issuer_name": "SYNTHETIC DEMO DATA", "segment": segment})
    assert response.status_code == 200, response.text
    return response.json()["deal"]["deal_id"]


def _upload(client: TestClient, deal_id: str, name: str, *pages: str) -> DealBundle:
    response = client.post(
        f"/api/deals/{deal_id}/documents",
        files={"file": (name, _text_pdf(*pages), "application/pdf")},
        data={"doc_type": "RHP", "source_tier": 1},
    )
    assert response.status_code == 200, response.text
    return DealBundle.model_validate(response.json())


@pytest.mark.parametrize(("source", "legacy"), [
    ("Reviewer Override", False), ("Synthetic Corrigendum.pdf", False), ("Reviewer Override", True),
])
def test_override_keeps_original_pdf_citation(tmp_path: Path, source: str, legacy: bool) -> None:
    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA")
    pdf = tmp_path / "synthetic.pdf"
    excerpt = "Profit after tax FY26: 37 crore"
    pdf.write_bytes(_text_pdf("SYNTHETIC DEMO DATA", excerpt))
    doc = DocumentRecord(deal_id=deal.deal_id, file_name=pdf.name, stored_path=str(pdf),
                         doc_type="RHP", source_tier=1, sha256="0" * 64, page_count=2)
    citation = SourceCitation(doc_id=doc.doc_id, file_name=doc.file_name, page_number=2,
                              section="Restated Financials", excerpt=excerpt,
                              bbox=[0.1, 0.2, 0.3, 0.4], crop_image_path="synthetic.png",
                              ocr_engine="pypdfium2")
    original = ExtractedFieldRecord(deal_id=deal.deal_id, field_key="pat_fy26", field_name="PAT FY26",
                                    category="financial", value="37", unit="INR_CR", citation=citation)
    bundle = DealBundle(deal=deal, documents=[doc], fields=[original])
    if legacy:
        legacy_citation = citation.model_copy(update={"ocr_engine": "manual", "excerpt": "Overridden 'pat_fy26'"})
        bundle.fields = [original.model_copy(update={"is_active": False}), original.model_copy(update={
            "field_id": "legacy-override", "original_field_id": original.field_id, "value": "39",
            "citation": legacy_citation, "validation_status": "OVERRIDDEN",
        })]

    rationale = "Reviewed the synthetic correction."
    updated, _, event = cascade.apply_override_cascade(bundle, "pat_fy26", "38", source, rationale, "Reviewer")
    override = next(f for f in updated.fields if f.is_active)
    assert override.citation == citation
    assert override.original_field_id == original.field_id
    assert rationale in (override.caveat or "")
    assert event.reason == rationale and event.source_file == source
    assert event.before_value == ("39" if legacy else "37")
    assert original.is_active
    if legacy:
        assert bundle.fields[1].citation == legacy_citation
    trace = verify_bundle_traceability(updated, extract_cited_pdf_page_texts(updated))
    assert trace["page_text_checked_count"] == (3 if legacy else 2)
    assert trace["coverage_pct"] == 100


@pytest.mark.parametrize(("segment", "heading", "detected"), [
    ("MAINBOARD", "PROSPECTUS", "PROSPECTUS"),
    ("SME", "DRAFT RED HERRING\nPROSPECTUS", "DRHP"),
    ("MAINBOARD", "RED HERRING PROSPECTUS\nSee the final Prospectus for details.", None),
])
def test_upload_flags_missing_fields_and_mislabeled_cover(
    client: TestClient, segment: str, heading: str, detected: str | None,
) -> None:
    deal_id = _new_deal(client, segment)
    bundle = _upload(client, deal_id, "synthetic.pdf", "SYNTHETIC DEMO DATA", heading)

    missing = {e.target_key: e for e in bundle.exceptions if e.category == "MISSING_FIELD"}
    fields = {f.field_key: f for f in bundle.fields}
    for key in ("pat_fy26", "total_debt_fy26", "cash_equivalents_fy26", "ebitda_fy26", "promoters", "issue_close_date"):
        assert missing[key].status == "OPEN"
        assert fields[key].value is None
        assert fields[key].validation_status == "MISSING_CRITICAL"
    assert fields["registered_office"].validation_status == "MISSING_NON_CRITICAL"
    assert ("market_maker_name" in missing) == (segment == "SME")
    assert ("pat_fy24" in missing) == (segment == "MAINBOARD")
    assert all(not section.verified_facts for section in bundle.ic_sections)

    warnings = [e for e in bundle.exceptions if e.target_key == bundle.documents[0].doc_id]
    if detected is None:
        assert warnings == []
    else:
        warning, = warnings
        assert warning.category == "RECONCILIATION_DIFF"
        assert warning.severity in {"LOW", "MEDIUM"}
        assert warning.candidates[0]["detected_doc_type"] == detected
        assert warning.candidates[0]["page_number"] == 2


def _fact(deal_id: str, key: str, value: str, **updates: Any) -> ExtractedFieldRecord:
    return ExtractedFieldRecord(
        deal_id=deal_id, field_key=key, field_name=key, category="financial", value=value,
        unit="INR_CR", citation=SourceCitation(doc_id="synthetic", file_name="synthetic.pdf"),
        **updates,
    )


def test_drafting_excludes_conflict_and_inactive_numbers() -> None:
    payloads = []

    class ProbeProvider(OfflineMockProvider):
        def draft_narrative(self, section_name, verified_facts_payload, confidentiality):
            payloads.append(verified_facts_payload["highlights"])
            return "SYNTHETIC DEMO DATA. Profit of 24680, EBITDA of 31415, and revenue of 53."

    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA")
    conflict = _fact(deal.deal_id, "pat_fy26", "24680", validation_status="CONFLICT")
    inactive = _fact(deal.deal_id, "ebitda_fy26", "31415", is_active=False)
    revenue = _fact(deal.deal_id, "revenue_fy26", "53")
    raw = _fact(deal.deal_id, "total_debt_fy26", "44556")
    exception = ExceptionRecord(deal_id=deal.deal_id, revision_id=1, category="CONFLICTING_VALUE",
                                severity="HIGH", target_key=raw.field_key, summary="Synthetic conflict")
    sections = draft_ic_sections(deal, [conflict, inactive, revenue, raw], [], [], [exception], [], [], ProbeProvider())
    assert payloads
    assert all({conflict.field_name, inactive.field_name, raw.field_name}.isdisjoint(p) for p in payloads)
    financial = next(s for s in sections if s.section_key == "financial_performance")
    assert financial.verified_facts == [revenue.field_id]
    assert financial.prose_numeric_verified is False
    assert set(financial.unverified_tokens) == {"24680", "31415"}


def test_upload_drafts_only_reconciled_facts(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def parse(doc, path, crops, *, llm_provider):
        pat = "17" if doc.file_name == "first.pdf" else "29"
        fields = [_fact(doc.deal_id, "revenue_fy26", "53"), _fact(doc.deal_id, "pat_fy26", pat)]
        for field in fields:
            field.citation.doc_id = doc.doc_id
            field.citation.file_name = doc.file_name
        return fields, []

    monkeypatch.setattr(api, "parse_rhp", parse)
    deal_id = _new_deal(client)
    first = _upload(client, deal_id, "first.pdf", "PROSPECTUS\nSYNTHETIC DEMO DATA")
    financial = next(s for s in first.ic_sections if s.section_key == "financial_performance")
    first_pat = next(f for f in first.fields if f.field_key == "pat_fy26")
    assert first_pat.field_id in financial.verified_facts
    approval = client.post(
        f"/api/deals/{deal_id}/sections/{financial.section_key}/status",
        headers={"X-User-Role": "REVIEWER"},
        json={"status": "APPROVED", "actor": "Reviewer", "reason": "Reviewed the synthetic draft."},
    )
    assert approval.status_code == 200, approval.text

    second = _upload(client, deal_id, "second.pdf", "RED HERRING PROSPECTUS\nSYNTHETIC DEMO DATA")
    assert any(e.category == "CONFLICTING_VALUE" and e.target_key == "pat_fy26" for e in second.exceptions)
    assert any(e.category == "RECONCILIATION_DIFF" and e.target_key == first.documents[0].doc_id
               for e in second.exceptions)
    pat_ids = {f.field_id for f in second.fields if f.field_key == "pat_fy26"}
    assert all(pat_ids.isdisjoint(s.verified_facts) for s in second.ic_sections)
    margin = next(m for m in second.metrics if m.metric_key == "pat_margin_fy26_pct")
    assert margin.result is None
    financial = next(s for s in second.ic_sections if s.section_key == "financial_performance")
    assert financial.reviewer_status == "NEEDS_RE_REVIEW"

    updated, _, _ = cascade.apply_override_cascade(second, "issuer_name", "Synthetic Reviewer Name",
                                                    "Reviewer Override", "Reviewed synthetic name.", "Reviewer")
    assert any(e.category == "CONFLICTING_VALUE" and e.target_key == "pat_fy26" for e in updated.exceptions)
    assert any(e.category == "RECONCILIATION_DIFF" and e.target_key == first.documents[0].doc_id
               for e in updated.exceptions)
    assert next(m for m in updated.metrics if m.metric_key == "pat_margin_fy26_pct").result is None


def test_export_helpers_exclude_unresolved_conflicts() -> None:
    from app.exports._helpers import extract_financial_matrix, resolve_field

    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA")
    conflict_pat = _fact(deal.deal_id, "pat_fy26", "24680", period="FY26", validation_status="CONFLICT")
    open_conflict_rev = _fact(deal.deal_id, "revenue_fy26", "530", period="FY26", validation_status="EXTRACTED")
    clean_debt = _fact(deal.deal_id, "total_debt_fy26", "120", period="FY26", validation_status="VERIFIED")
    exc = ExceptionRecord(
        deal_id=deal.deal_id,
        revision_id=1,
        category="CONFLICTING_VALUE",
        severity="HIGH",
        target_key="revenue_fy26",
        summary="Synthetic conflict",
        status="OPEN",
    )
    bundle = DealBundle(
        deal=deal,
        fields=[conflict_pat, open_conflict_rev, clean_debt],
        exceptions=[exc],
    )
    assert resolve_field(bundle, "pat_fy26") is None
    assert resolve_field(bundle, "revenue_fy26") is None
    assert resolve_field(bundle, "total_debt_fy26") is not None
    assert resolve_field(bundle, "pat_fy26", include_conflicts=True) is not None
    periods, grid = extract_financial_matrix(bundle)
    assert [p["period"] for p in periods] == ["FY26"]
    assert ("pat", "FY26") not in grid
    assert ("revenue_from_ops", "FY26") not in grid
    assert ("total_borrowings", "FY26") in grid


def test_cascade_has_no_llm_or_network_imports() -> None:
    tree = ast.parse(Path(cascade.__file__).read_text(encoding="utf-8-sig"))
    forbidden = {"openai", "anthropic", "google", "boto3", "ollama", "httpx", "requests", "urllib",
                 "http", "socket", "aiohttp", "app.llm"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            assert not any(module == prefix or module.startswith(prefix + ".") for prefix in forbidden)
