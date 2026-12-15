"""Public RHP text benchmark. Copyright (c) Dev Kumar Sharma.

No source copies or crop images are written. Crop/bbox work is excluded from timing.
JSON has stable ordering and no generated IDs; wall-clock timings vary by run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pypdfium2 as pdfium
from app.contracts.schemas import DealBundle, DealSummary, DocumentRecord
from app.engine import compute_metrics, reconcile_fields
from app.ingestion.pack_parsers import _pdf_page_text, parse_rhp
from app.ingestion.toc_router import CHAPTER_PATTERNS, build_rhp_chapter_index
from app.ingestion.traceability import verify_bundle_traceability

CORE_KEYS = (
    "issuer_name",
    "cin",
    "registered_office",
    "promoters",
    "face_value",
    "brlm_names",
    "registrar_name",
    "offer_structure",
    "fresh_issue_cr",
    "fresh_issue_shares",
    "ofs_shares",
    "total_offer_shares",
    "revenue_fy26",
    "revenue_fy25",
    "revenue_fy24",
    "pat_fy26",
    "pat_fy25",
    "pat_fy24",
    "net_worth_fy26",
    "ebitda_fy26",
)


def benchmark(path: Path) -> dict:
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    with pdfium.PdfDocument(str(path)) as pdf:
        count = len(pdf)
    start = time.perf_counter()
    chapters = build_rhp_chapter_index(path)
    toc_seconds = time.perf_counter() - start
    doc = DocumentRecord(
        doc_id="public-rhp",
        deal_id="benchmark",
        file_name=path.name,
        doc_type="RHP",
        source_tier=1,
        sha256=sha,
        page_count=count,
    )
    start = time.perf_counter()
    with (
        patch("app.ingestion.pack_parsers.render_page_crop", return_value=None),
        patch(
            "app.ingestion.pack_parsers._find_line_bbox_pdfplumber", return_value=None
        ),
    ):
        fields, peers = parse_rhp(doc, path, path.parent)
    parse_seconds = time.perf_counter() - start
    deal = DealSummary(
        deal_id="benchmark",
        issuer_name="Public filing benchmark",
        offer_structure="MIXED_FRESH_AND_OFS",
    )
    bundle = DealBundle(deal=deal, documents=[doc], fields=fields, peer_rows=peers)
    with pdfium.PdfDocument(str(path)) as pdf:
        pages = {
            (doc.doc_id, f.citation.page_number): _pdf_page_text(
                pdf, f.citation.page_number
            )
            for f in fields
            if f.value is not None
            and f.citation.page_number
            and 1 <= f.citation.page_number <= count
        }
        chapter_checks = {}
        for key, pattern in CHAPTER_PATTERNS:
            if key in chapters:
                info = chapters[key]
                text = _pdf_page_text(pdf, info["physical_start"])
                chapter_checks[key] = any(
                    pattern.search(line.strip()) for line in text.splitlines()[:24]
                )
    for field in fields:
        if field.value is not None:
            pages.setdefault((doc.doc_id, field.citation.page_number), "")
    trace = verify_bundle_traceability(bundle, pages, min_ratio=0.80)
    if not trace["total_material_fields"]:
        trace["coverage_pct"] = 0.0
        trace["all_passed"] = False
        trace["failures"].append({"reasons": ["NO_EXTRACTED_EVIDENCE"]})
    for failure in trace["failures"]:
        failure.pop("field_id", None)
    active, conflicts = reconcile_fields(deal.deal_id, 1, fields, [doc])
    structure_field = active.get("offer_structure")
    structure = structure_field.value if structure_field else None
    if structure in {"OFS_ONLY", "FRESH_ISSUE", "MIXED_FRESH_AND_OFS"}:
        deal.offer_structure = structure
    # Unknown structure uses mixed only for the smoke test, avoiding implied zero components.
    metrics, exceptions = compute_metrics(deal, active, [], peers)
    rows = [
        {
            "field_key": f.field_key,
            "value": f.value,
            "unit": f.unit,
            "period": f.period,
            "physical_page": f.citation.page_number,
            "confidence": f.confidence,
            "section": f.citation.section,
            "excerpt": f.citation.excerpt,
            "evidence": "EXTRACTED",
        }
        for f in fields
    ]
    return {
        "file_name": path.name,
        "sha256": sha,
        "bytes": path.stat().st_size,
        "pages": count,
        "timing_scope": "Text only; crop rendering and bbox lookup disabled",
        "toc_seconds": round(toc_seconds, 6),
        "parse_seconds": round(parse_seconds, 6),
        "chapters": chapters,
        "chapters_found": sum(k in chapters for k, _ in CHAPTER_PATTERNS),
        "chapters_expected": len(CHAPTER_PATTERNS),
        "chapter_heading_checks": chapter_checks,
        "non_null_fields": sum(f.value is not None for f in fields),
        "fields": rows,
        "core_fields": {
            k: next((f.value for f in fields if f.field_key == k), None)
            for k in CORE_KEYS
        },
        "traceability": trace,
        "engine": {
            "crashed": False,
            "extracted_offer_structure": structure,
            "smoke_test_offer_structure": deal.offer_structure,
            "api": "compute_metrics",
            "metrics": len(metrics),
            "reconciliation_exceptions": len(conflicts),
            "calculation_exceptions": len(exceptions),
        },
        "limitations": [
            "Traceability measures excerpt grounding, not semantic accuracy.",
            "Missing-input engine exceptions are expected, not crashes.",
        ],
    }


def markdown(result: dict) -> str:
    trace = result["traceability"]
    pct = (
        Decimal(trace["passed_count"])
        * 100
        / Decimal(trace["total_material_fields"] or 1)
    )
    lines = [
        "# Public RHP generalization scorecard",
        "",
        f"File: {result['file_name']}",
        f"SHA-256: {result['sha256']}",
        f"Pages: {result['pages']}; chapters: {result['chapters_found']}/{result['chapters_expected']}",
        f"TOC: {result['toc_seconds']} s; parse: {result['parse_seconds']} s",
        result["timing_scope"],
        f"Strict excerpt traceability: {pct:.2f}%",
        "",
        "| Field [EXTRACTED] | Value | Unit | Period | Physical page | Confidence | Excerpt |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in result["fields"]:
        cells = [
            f[k]
            for k in (
                "field_key",
                "value",
                "unit",
                "period",
                "physical_page",
                "confidence",
            )
        ]
        cells.append(f["excerpt"][:160])
        lines.append(
            "| "
            + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells)
            + " |"
        )
    lines.extend(
        [
            "",
            "Core fields absent from extraction: "
            + ", ".join(k for k, v in result["core_fields"].items() if v is None),
            "",
            "Engine: " + json.dumps(result["engine"], sort_keys=True),
            "",
            *result["limitations"],
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--md-out", type=Path)
    args = parser.parse_args()
    result = benchmark(args.pdf)
    payload = json.dumps(result, indent=2, ensure_ascii=True, sort_keys=True)
    if args.json_out:
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(markdown(result), encoding="utf-8")
    print(payload)
    return 0 if result["traceability"]["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
