"""Synthetic verification for the numeric prose gate and live source traceability.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.contracts.schemas import (
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExtractedFieldRecord,
    ICNoteSection,
    SourceCitation,
    TraceabilityReport,
)
from app.exports.word_exporter import ProseVerificationError, export_ic_note_docx
from app.ingestion.traceability import extract_cited_pdf_page_texts
from app.storage.db import AuricStore

DEAL_URL = "/api/deals/synthetic-p7"
ACK_URL = f"{DEAL_URL}/sections/exec_summary/acknowledge-prose"
EXCERPT = "SYNTHETIC DEMO DATA. Sample lot size is 37 shares."
RATIONALE = "Synthetic reviewer checked the flagged value against the test prospectus."
BLOCKED = [{
    "section_key": "exec_summary",
    "section_name": "Executive Summary",
    "unverified_tokens": ["731.49"],
}]


def write_synthetic_pdf(path: Path) -> None:
    stream = f"BT /F1 12 Tf 40 720 Td ({EXCERPT}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(b"%d 0 obj\n%s\nendobj\n" % (index, obj))
    xref_offset = len(pdf)
    pdf.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        pdf.extend(b"%010d 00000 n \n" % offset)
    pdf.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref_offset)
    path.write_bytes(pdf)


@pytest.fixture
def bundle(tmp_path: Path) -> DealBundle:
    pdf = tmp_path / "SYNTHETIC.PDF"
    write_synthetic_pdf(pdf)
    deal = DealSummary(deal_id="synthetic-p7", issuer_name="SYNTHETIC DEMO DATA", is_synthetic=True)
    document = DocumentRecord(
        doc_id="synthetic-pdf",
        deal_id=deal.deal_id,
        doc_type="RHP",
        file_name=pdf.name,
        stored_path=str(pdf),
        source_tier=1,
        sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
        page_count=1,
    )
    citation = SourceCitation(
        doc_id=document.doc_id, file_name=document.file_name, page_number=1, section="Fixture", excerpt=EXCERPT
    )
    field = ExtractedFieldRecord(
        deal_id=deal.deal_id,
        field_key="lot_size",
        field_name="Lot Size",
        category="issue",
        value="37",
        unit="COUNT",
        citation=citation,
    )
    section = ICNoteSection(
        deal_id=deal.deal_id,
        section_key="exec_summary",
        section_name="Executive Summary",
        order_index=1,
        narrative="The synthetic draft used the value 731.49.",
        prose_numeric_verified=False,
        unverified_tokens=["731.49"],
    )
    return DealBundle(deal=deal, documents=[document], fields=[field], ic_sections=[section])


@pytest.fixture
def store(tmp_path: Path) -> AuricStore:
    return AuricStore(tmp_path / "synthetic.db")


@pytest.fixture
def client(tmp_path: Path, store: AuricStore) -> TestClient:
    return TestClient(create_app(
        db_path=store.db_path,
        crops_root=tmp_path / "crops",
        uploads_root=tmp_path / "uploads",
        exports_root=tmp_path / "exports",
        pack_dir=tmp_path / "synthetic-only",
    ), headers={"X-User-Role": "REVIEWER"})


def save_fixture(store: AuricStore, bundle: DealBundle) -> None:
    store.create_deal(bundle.deal)
    store.save_revision(bundle)


def docx_xml(source: Path | BytesIO) -> str:
    with ZipFile(source) as archive:
        return archive.read("word/document.xml").decode("utf-8")


def test_word_export_gate_warns_on_bypass_and_displays_acknowledgement(bundle: DealBundle, tmp_path: Path) -> None:
    out = tmp_path / "note.docx"
    with pytest.raises(ProseVerificationError, match=r"exec_summary.*731\.49") as raised:
        export_ic_note_docx(bundle, out)
    assert raised.value.blocked_sections == BLOCKED
    assert not out.exists()

    export_ic_note_docx(bundle, out, enforce_prose_gate=False)
    assert "PROSE NUMERIC VERIFICATION WARNING" in docx_xml(out)

    section = bundle.ic_sections[0]
    section.prose_override_acknowledged = True
    section.prose_override_rationale = RATIONALE
    export_ic_note_docx(bundle, out)
    xml = docx_xml(out)
    assert "REVIEWER-ACKNOWLEDGED PROSE OVERRIDE" in xml
    assert RATIONALE in xml
    assert "PROSE NUMERIC VERIFICATION WARNING" not in xml

    export_ic_note_docx(bundle, out, role="AUDITOR")
    xml = docx_xml(out)
    assert "REVIEWER-ACKNOWLEDGED PROSE OVERRIDE" in xml
    assert RATIONALE not in xml


def test_docx_and_pdf_routes_share_the_gate(
    client: TestClient, store: AuricStore, bundle: DealBundle, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture(store, bundle)
    converted_docs = []

    def convert(docx: Path, pdf: Path) -> Path:
        converted_docs.append(docx_xml(docx))
        write_synthetic_pdf(pdf)
        return pdf

    monkeypatch.setattr("app.api.main.convert_docx_to_pdf", convert)
    for extension in ("docx", "pdf"):
        blocked = client.get(f"{DEAL_URL}/export/{extension}")
        assert blocked.status_code == 409
        assert blocked.json()["detail"]["blocked_sections"] == BLOCKED
        assert "731.49" in blocked.json()["detail"]["message"]
    assert not converted_docs
    auditor = client.get(f"{DEAL_URL}/export/docx", headers={"X-User-Role": "AUDITOR"})
    assert auditor.status_code == 409
    assert "731.49" not in auditor.text

    draft = client.get(f"{DEAL_URL}/export/docx", params={"allow_unverified_prose": "true"})
    assert draft.status_code == 200
    assert "PROSE NUMERIC VERIFICATION WARNING" in docx_xml(BytesIO(draft.content))
    draft_pdf = client.get(f"{DEAL_URL}/export/pdf", params={"allow_unverified_prose": "true"})
    assert draft_pdf.status_code == 200
    assert "PROSE NUMERIC VERIFICATION WARNING" in converted_docs[-1]
    events = store.list_audit_events(bundle.deal.deal_id)
    assert {event.target_type for event in events if "bypass enabled" in event.reason} == {"EXPORT_DOCX", "EXPORT_PDF"}

    assert client.post(ACK_URL, json={"reason": RATIONALE}).status_code == 200
    assert client.get(f"{DEAL_URL}/export/docx").status_code == 200
    assert client.get(f"{DEAL_URL}/export/pdf").status_code == 200
    assert RATIONALE in converted_docs[-1]
    assert client.get(f"{DEAL_URL}/export/docx", params={"revision": 1}).status_code == 409


def test_acknowledgement_checks_role_and_rationale_and_preserves_v1(
    client: TestClient, store: AuricStore, bundle: DealBundle
) -> None:
    save_fixture(store, bundle)
    for role in ("AUDITOR", "ANALYST"):
        denied = client.post(ACK_URL, headers={"X-User-Role": role}, json={"reason": RATIONALE})
        assert denied.status_code == 403
    assert client.post(ACK_URL, json={"reason": "   "}).status_code == 422
    assert client.post(ACK_URL, json={"reason": "Before\fafter"}).status_code == 422
    assert client.post(ACK_URL.replace("exec_summary", "missing"), json={"reason": RATIONALE}).status_code == 404
    assert client.post(ACK_URL.replace("synthetic-p7", "missing"), json={"reason": RATIONALE}).status_code == 404
    assert store.get_revision(bundle.deal.deal_id, 2) is None

    response = client.post(
        ACK_URL, params={"revision": 1}, json={"actor": "Fixture Reviewer", "reason": f" {RATIONALE} "}
    )
    assert response.status_code == 200
    updated = DealBundle.model_validate(response.json())
    assert updated.deal.active_revision == 2
    assert updated.ic_sections[0].revision_id == 2
    assert updated.ic_sections[0].prose_override_acknowledged
    assert updated.ic_sections[0].prose_override_rationale == RATIONALE
    assert not updated.ic_sections[0].prose_numeric_verified
    event, = updated.audit_events
    assert (event.action, event.target_key, event.version, event.actor, event.actor_role) == (
        "PROSE_OVERRIDE_ACKNOWLEDGED", "exec_summary", 2, "Fixture Reviewer", "REVIEWER"
    )
    assert (event.target_type, event.before_value, event.after_value, event.reason) == (
        "IC_SECTION", "UNVERIFIED", "ACKNOWLEDGED", RATIONALE
    )
    assert store.get_revision(bundle.deal.deal_id, 1) == bundle
    assert store.get_revision(bundle.deal.deal_id, 2) == updated

    stale = client.post(ACK_URL, params={"revision": 1}, json={"reason": RATIONALE})
    assert stale.status_code == 409
    retry = client.post(ACK_URL, json={"reason": RATIONALE})
    assert retry.json() == response.json()
    for suffix in ("", "/export/audit.csv", "/export/audit.json"):
        auditor = client.get(f"{DEAL_URL}{suffix}", headers={"X-User-Role": "AUDITOR"})
        assert auditor.status_code == 200
        assert RATIONALE not in auditor.text


def test_acknowledgement_rolls_back_if_audit_append_fails(
    client: TestClient, store: AuricStore, bundle: DealBundle, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture(store, bundle)

    def fail_append(self, event):
        raise RuntimeError("Synthetic audit write failure")

    monkeypatch.setattr(AuricStore, "append_audit", fail_append)
    with pytest.raises(RuntimeError, match="Synthetic audit write failure"):
        client.post(ACK_URL, json={"reason": RATIONALE})
    assert store.get_revision(bundle.deal.deal_id) == bundle
    assert store.get_revision(bundle.deal.deal_id, 2) is None


def test_acknowledgement_rejects_a_revision_with_changed_prose(
    client: TestClient, store: AuricStore, bundle: DealBundle
) -> None:
    save_fixture(store, bundle)
    bundle.deal.active_revision = 2
    bundle.ic_sections[0].revision_id = 2
    bundle.ic_sections[0].narrative = "A different synthetic draft flagged 842.13."
    bundle.ic_sections[0].unverified_tokens = ["842.13"]
    store.save_revision(bundle)

    stale = client.post(ACK_URL, params={"revision": 1}, json={"reason": RATIONALE})
    assert stale.status_code == 409
    assert store.get_revision(bundle.deal.deal_id) == bundle


def test_traceability_checks_cited_pdf_text_and_respects_revision(
    client: TestClient, store: AuricStore, bundle: DealBundle
) -> None:
    save_fixture(store, bundle)
    right_page = bundle.fields[0].model_copy(deep=True)
    right_page.field_id = "duplicate-citation"
    wrong_excerpt = bundle.fields[0].model_copy(deep=True)
    wrong_excerpt.field_id = "hallucinated-excerpt"
    wrong_excerpt.citation.excerpt = "Volcanic ash obscured the northern horizon."
    wrong_page = bundle.fields[0].model_copy(deep=True)
    wrong_page.field_id = "out-of-range"
    wrong_page.citation.page_number = 2

    bundle.deal.active_revision = 2
    bundle.fields.extend([right_page, wrong_excerpt, wrong_page])
    store.save_revision(bundle)
    assert extract_cited_pdf_page_texts(bundle) == {("synthetic-pdf", 1): EXCERPT}

    url = f"{DEAL_URL}/traceability"
    response = client.get(url, params={"revision": 1})
    assert response.status_code == 200
    good = TraceabilityReport.model_validate(response.json())
    assert good.all_passed and good.coverage_pct == 100.0 and good.page_text_checked_count == 1

    response = client.get(url)
    assert response.status_code == 200
    report = TraceabilityReport.model_validate(response.json())
    assert not report.all_passed and report.page_text_checked_count == 3
    assert report.passed_count == 2 and report.total_material_fields == 4
    assert {failure["field_id"]: failure["reasons"] for failure in report.failures} == {
        "hallucinated-excerpt": ["EXCERPT_MISMATCH"], "out-of-range": ["INVALID_PAGE_NUMBER"]
    }
    assert client.get(url, params={"revision": 3}).status_code == 404


def test_auditor_traceability_skips_restricted_pages(
    client: TestClient, store: AuricStore, bundle: DealBundle, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle.documents[0].confidentiality = "RESTRICTED"
    bundle.fields[0].citation.excerpt = "Synthetic restricted excerpt stored separately."
    missing = bundle.fields[0].model_copy(update={"field_id": "missing", "value": None})
    bundle.fields.append(missing)
    save_fixture(store, bundle)

    def unexpected_open(*args, **kwargs):
        pytest.fail("A restricted PDF was opened for AUDITOR")

    monkeypatch.setattr("app.ingestion.traceability.pdfium.PdfDocument", unexpected_open)
    response = client.get(f"{DEAL_URL}/traceability", headers={"X-User-Role": "AUDITOR"})
    assert response.status_code == 200
    report = TraceabilityReport.model_validate(response.json())
    assert report.total_material_fields == 1
    assert report.all_passed and report.page_text_checked_count == 0
    assert "Synthetic restricted excerpt" not in response.text


def test_unavailable_pdf_leaves_metadata_checks_available(bundle: DealBundle, tmp_path: Path) -> None:
    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"SYNTHETIC DEMO DATA, invalid PDF")
    for path in (tmp_path / "missing.pdf", tmp_path / "attachment.txt", corrupt):
        bundle.documents[0].stored_path = str(path)
        assert extract_cited_pdf_page_texts(bundle) == {}
