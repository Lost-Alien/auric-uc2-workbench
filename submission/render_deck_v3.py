"""Render submission/deck_v3.html into a 16:9 vector PDF, 1920x1080 slide PNGs, and PPTX with speaker notes.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators · AUreka 2026 Track UC2).
Zero-AGPL rendering via Chromium headless + pypdfium2 (Apache-2.0 / BSD-3-Clause) + python-pptx (MIT).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "deck_v3.html"
PDF_PATH = ROOT / "AUreka_UC2_The_Orchestrators_FINAL.pdf"
PPTX_PATH = ROOT / "AUreka_UC2_The_Orchestrators_FINAL.pptx"
PNG_DIR = ROOT / "slides_png_v3"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

SPEAKER_NOTES = [
    "Slide 1 (Cover — 15s): Open with our editorial thesis — IPO Committee Review Workbench turns 554-page filings, scanned policies, and bilingual price-band ads into an auditable Investment Committee pack that stays accurate when a draft changes right before bidding opens. Decision-support only; humans review and approve every output.",
    "Slide 2 (Problem — 20s): Highlight the four real AU Bank DCM bottlenecks: 554+ page filings mixing INR millions vs crores, scanned 13-page investment policy plus Hindi (Jansatta) and English (Financial Express) ads, cross-document conflicts, and stale numbers after late revisions. Emphasize that 70% of UC2's rubric grades deterministic extraction, math, traceability, and policy compliance.",
    "Slide 3 (Solution — 25s): Walk through the 7-stage pipeline and three strict non-negotiable boundaries: AI suggests structured fields and bound prose; pure Python Decimal computes all formulas and policy checks (zero LLM imports enforced in CI); human DCM reviewers resolve every conflict with mandatory rationale (HTTP 422 if blank). Highlight the Post-Generation Numeric Prose Verifier.",
    "Slide 4 (Signature Differentiator — 35s): Illustrative synthetic walkthrough (BharatOptics Ltd., 20 Cr shares, INR 15 Cr bid). Show how overriding one conflicting upper offer price from INR 102 (EN draft) to INR 99 (Hindi Jansatta corrigendum) triggers a deterministic BFS cascade: post-issue M-Cap drops INR 2,040 to INR 1,980 Cr, flipping the >= INR 2,000 Cr gate from PASS to FAIL and setting Max Valid Bid to INR 0. Stop-loss assumes acquisition price = offer price. Only affected Excel cells and 3 IC sections are flagged; v1 remains byte-identical.",
    "Slide 5 (Source Hierarchy & OCR — 25s): Walk down the exact 6-tier UC2 source hierarchy — reminding judges that Tier 6 (previous notes) is format/logic reference only, never primary fact, and higher tier never silently overrides a conflict. Explain fast 554-page SEBI ICDR Schedule VI routing (<2s TOC index, ~55 priority pages, full FTS5 fallback) and our Apache-2.0 bilingual PaddleOCR pipeline with confidence < 0.75 triage to VLM crop review.",
    "Slide 6 (Architecture & Licensing — 25s): Present the zero-AGPL commercial stack tailored for bank PoC/incubation: pypdfium2 replaces AGPL PyMuPDF; Apache-2.0 PaddleOCR replaces revenue-capped Surya weights; openpyxl + python-docx (MIT). Explain data-tier LLMProvider routing: INTERNAL_REDACTED & CME stay on local GPU (no egress), AWS Bedrock PrivateLink is a distinct VPC trust zone (not an air gap), OpenAI handles public filings, offline_mock backs CI/Finale.",
    "Slide 7 (Policy Engine & Bid Headroom — 25s): Cover all 7 mandatory brief policy checks plus Issuer, Instrument, Annual, and CME (as on 30-Sep-2026) limits with RBI 40%/20% CME context. Note exact clause IDs remain UNVERIFIED_CLAUSE until the official 13-page policy arrives on Dec 10. Highlight the 4-state evaluation model, unrounded Decimal guards, and the Live Bid What-If Calculator (eligibility checked FIRST -> INR 0 if blocked).",
    "Slide 8 (Domain Mastery & Reusability — 25s): Show Tonbo Imaging structural edge cases (clearly labeled unverified public preview): 100% OFS (zero fresh proceeds), FY24-26 profitable yet FY26 contracted YoY (PASS + risk flag), exact unrounded anchor math 36,48,013 x INR 700 = INR 255.36091 Cr, SEBI 50% 30d/90d staggered lock-in, and licensing-gated rating rationale. Contrast Mainboard vs SME YAML profile switching.",
    "Slide 9 (Deliverables & Contracts — 20s): Showcase the 4 committee outputs: live '=' Excel IPO Working (recalculated via headless LibreOffice since openpyxl doesn't evaluate formulas), 10-section Draft IC Note tagging [EXTRACTED] / [CALCULATED] / [AI NARRATIVE] with human sign-off box, 6-class Exception Report, and append-only Audit Trail CSV/JSON. Point to the 5 frozen brief-mandated Pydantic v2 record contracts.",
    "Slide 10 (Workbench UI — 25s): Walk through the 3-pane split click-to-cite mockup (illustrative synthetic data): SHA-256 Document Vault (left), Extracted Facts + active inline conflict drawer requiring rationale (center), and the aged-newsprint Hindi Jansatta ad crop highlighting 'मूल्य दायरा: ₹95 से ₹99 प्रति शेयर' with bbox coordinates and OCR telemetry (right). Mention simulated 3-role RBAC, confidentiality masking, and immutable v1/v2 versions.",
    "Slide 11 (Evaluation & Fault Tests — 20s): Map all 7 official UC2 rubric weights with exact automated verification formulas in eval/run_benchmark.py alongside highlights from our 15-case adversarial pytest fault-injection suite (FAULT-01 through FAULT-15). Reiterate strict honesty: Idea Phase is design-ready with zero fabricated benchmark scores claimed prior to the Dec 10 Tonbo pack.",
    "Slide 12 (Roadmap & Team — 20s): Close with the 3-wave 11-day Prototype execution plan (Dec 10-12 calibration, Dec 13-15 integration, Dec 16-20 gold benchmark & hardening, 6 PM IST Dec 20 buffer ahead of 11:59 PM close, Dec 28 Jaipur Finale) and clear parallel ownership across Dev Kumar Sharma, Abhay Gupta, Ayushi Sehgal, and Saket Jain. Close: Every figure traceable to a page. Every formula reproducible. Every investment decision owned by a human.",
]


def find_browser() -> Path:
    for path in CHROME_CANDIDATES:
        if path.exists():
            return path
    raise FileNotFoundError("No Chromium-based browser found for headless PDF rendering.")


def render_pdf(browser: Path, html_path: Path, pdf_path: Path) -> None:
    file_url = html_path.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=12000",
        f"--print-to-pdf={pdf_path.resolve()}",
        file_url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(
            f"Headless PDF render failed (exit {result.returncode}):\n{result.stderr}"
        )


def render_pngs(pdf_path: Path, out_dir: Path, scale: float = 2.0) -> list[Path]:
    import pypdfium2 as pdfium  # Apache-2.0 / BSD-3 (zero AGPL)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = pdfium.PdfDocument(str(pdf_path))
    outputs: list[Path] = []
    # 13.333333in * 72pt = 960pt wide -> scale=2.0 yields crisp 1920x1080 PNGs
    for idx in range(len(doc)):
        page = doc[idx]
        w, h = page.get_size()
        if idx == 0:
            print(f"PDF page 1 size: {w:.2f} x {h:.2f} pt (ratio {w/h:.4f})")
        bitmap = page.render(scale=scale)
        pil_img = bitmap.to_pil()
        out_path = out_dir / f"slide_{idx + 1:02d}.png"
        pil_img.save(out_path, format="PNG", optimize=True)
        outputs.append(out_path)
    doc.close()
    return outputs


def build_pptx_from_pngs(png_paths: list[Path], pptx_path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for idx, png in enumerate(png_paths):
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(
            str(png), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height
        )
        if idx < len(SPEAKER_NOTES):
            notes_tf = slide.notes_slide.notes_text_frame
            notes_tf.text = SPEAKER_NOTES[idx]
    prs.save(str(pptx_path))


def main() -> int:
    if not HTML_PATH.exists():
        print(f"Missing {HTML_PATH}", file=sys.stderr)
        return 1

    browser = find_browser()
    print(f"Using browser: {browser}")
    render_pdf(browser, HTML_PATH, PDF_PATH)
    size_mb = PDF_PATH.stat().st_size / (1024 * 1024)
    print(f"PDF written: {PDF_PATH} ({size_mb:.3f} MB)")

    pngs = render_pngs(PDF_PATH, PNG_DIR, scale=2.0)
    print(f"Rendered {len(pngs)} PNG slides into {PNG_DIR}")
    for p in pngs:
        print(f"  - {p.name} ({p.stat().st_size // 1024} KB)")

    build_pptx_from_pngs(pngs, PPTX_PATH)
    pptx_mb = PPTX_PATH.stat().st_size / (1024 * 1024)
    print(f"PPTX written: {PPTX_PATH} ({pptx_mb:.3f} MB) with {min(len(pngs), len(SPEAKER_NOTES))} speaker notes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
