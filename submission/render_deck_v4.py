"""Render submission/deck_v4.html into:
1. AURIC_AUreka_UC2_The_Orchestrators_FINAL.pdf  (feather-light pure vector PDF for HackerEarth)
2. AURIC_AUreka_UC2_Mobile_Fast.pdf              (instant single-image-per-slide mobile PDF, 4:4:4 JPEG)
3. AURIC_AUreka_UC2_The_Orchestrators_FINAL.pptx (lightweight crisp PPTX + 12 AURIC speaker notes)
4. slides_png_v4/ & slides_jpg_v4/               (1920x1080 inspection PNGs + fast Canva JPEGs)

Copyright (c) Dev Kumar Sharma (Team The Orchestrators · AUreka 2026 Track UC2).
Zero-AGPL rendering via Chromium headless + pypdfium2 (Apache-2.0 / BSD-3-Clause) + Pillow + python-pptx.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "deck_v4.html"
PDF_VECTOR_PATH = ROOT / "AURIC_AUreka_UC2_The_Orchestrators_FINAL.pdf"
PDF_MOBILE_PATH = ROOT / "AURIC_AUreka_UC2_Mobile_Fast.pdf"
PPTX_PATH = ROOT / "AURIC_AUreka_UC2_The_Orchestrators_FINAL.pptx"
PNG_DIR = ROOT / "slides_png_v4"
JPG_DIR = ROOT / "slides_jpg_v4"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

SPEAKER_NOTES = [
    "Slide 1 (Cover, 15s): Introduce AURIC (Auditable Unified RHP Ingestion and Compliance), our IPO Committee Review Workbench for AU Small Finance Bank Track UC2. Turns 554-page filings, scanned policies, and bilingual ads into an auditable IC pack that stays accurate when a draft changes right before bidding opens. Decision-support only; humans approve every output.",
    "Slide 2 (Problem, 20s): Highlight the four real AU Bank DCM bottlenecks: 554+ page filings mixing INR millions vs crores, scanned 13-page investment policy plus Hindi (Jansatta) and English (Financial Express) ads, cross-document conflicts, and stale numbers after late revisions. Emphasize that 70% of UC2's rubric grades deterministic extraction, math, traceability, and policy compliance.",
    "Slide 3 (Solution, 25s): Walk through AURIC's 7-stage pipeline and three strict non-negotiable boundaries: AI suggests structured fields and bound prose; pure Python Decimal computes all formulas and policy checks (zero LLM imports enforced in CI); human DCM reviewers resolve every conflict with mandatory rationale (HTTP 422 if blank). Highlight the Post-Generation Numeric Prose Verifier.",
    "Slide 4 (Signature Differentiator, 35s): Illustrative synthetic walkthrough (BharatOptics Ltd., 20 Cr shares, v1 band INR 100-102, INR 15 Cr bid). Show how overriding one conflicting upper offer price from INR 102 (Financial Express EN price-band ad) to INR 99 (Hindi Jansatta corrigendum) triggers a deterministic BFS cascade: post-issue M-Cap drops INR 2,040 to INR 1,980 Cr, flipping the >= INR 2,000 Cr gate from PASS to FAIL and setting Max Valid Bid to INR 0. Stop-loss assumes acquisition price = offer price. Only affected Excel cells and 3 IC sections are flagged; v1 remains byte-identical.",
    "Slide 5 (Source Hierarchy & OCR, 25s): Walk down the exact 6-tier UC2 source hierarchy, noting that Tier 6 (previous notes) is format/logic reference only, never primary fact, and higher tier never silently overrides a conflict. Explain fast 554-page SEBI ICDR Schedule VI routing (<2s TOC index, ~55 priority pages, full FTS5 fallback) and our Apache-2.0 bilingual PaddleOCR pipeline with confidence < 0.75 triage to VLM crop review.",
    "Slide 6 (Architecture & Licensing, 25s): Present AURIC's zero-AGPL commercial stack tailored for bank PoC/incubation: pypdfium2 replaces AGPL PyMuPDF; Apache-2.0 PaddleOCR replaces revenue-capped Surya weights; openpyxl + python-docx (MIT). Explain data-tier LLMProvider routing: INTERNAL_REDACTED & CME stay on local GPU (no egress), AWS Bedrock PrivateLink is a distinct VPC trust zone (not an air gap), OpenAI handles public filings, offline_mock backs CI/Finale.",
    "Slide 7 (Policy Engine & Bid Headroom, 25s): Cover all 7 mandatory brief policy checks plus Issuer, Instrument, Annual, and CME (as on 30-Sep-2026) limits with RBI 40%/20% CME context. Note exact clause IDs remain UNVERIFIED_CLAUSE until the official 13-page policy arrives on Dec 10. Highlight the 4-state evaluation model, unrounded Decimal guards, and the Live Bid What-If Calculator (eligibility checked first, so INR 0 if blocked).",
    "Slide 8 (Domain Mastery & Reusability, 25s): Show Tonbo Imaging structural edge cases (clearly labeled unverified public preview): 100% OFS (zero fresh proceeds), FY24-26 profitable yet FY26 contracted YoY (PASS + risk flag), exact unrounded anchor math 36,48,013 x INR 700 = INR 255.36091 Cr, SEBI 50% 30d/90d staggered lock-in, and licensing-gated rating rationale. Contrast Mainboard vs SME YAML profile switching.",
    "Slide 9 (Deliverables & Contracts, 20s): Showcase the 4 committee outputs: live '=' Excel IPO Working (recalculated via headless LibreOffice since openpyxl doesn't evaluate formulas), 10-section Draft IC Note tagging [EXTRACTED] / [CALCULATED] / [AI NARRATIVE] with human sign-off box, 6-class Exception Report, and append-only Audit Trail CSV/JSON. Point to the 5 frozen brief-mandated Pydantic v2 record contracts.",
    "Slide 10 (Workbench UI, 25s): Walk through AURIC's 3-pane split click-to-cite mockup (illustrative synthetic data): SHA-256 Document Vault (left), Extracted Facts + active inline conflict drawer requiring rationale (center), and the aged-newsprint Hindi Jansatta ad crop highlighting 'मूल्य दायरा: ₹95 से ₹99 प्रति शेयर' with bbox coordinates and OCR telemetry (right). Mention simulated 3-role RBAC, confidentiality masking, and immutable v1/v2 versions.",
    "Slide 11 (Evaluation & Fault Tests, 20s): Map all 7 official UC2 rubric weights with exact automated verification formulas in eval/run_benchmark.py alongside highlights from our 15-case adversarial pytest fault-injection suite (FAULT-01 through FAULT-15). Reiterate strict honesty: Idea Phase is design-ready with zero fabricated benchmark scores claimed prior to the Dec 10 Tonbo pack.",
    "Slide 12 (Roadmap & Team, 20s): Close with AURIC's 3-wave 10-day Prototype execution plan (Dec 10-12 calibration, Dec 13-15 integration, Dec 16-20 gold benchmark & hardening, 6 PM IST Dec 20 buffer ahead of 11:59 PM close, Dec 28 Jaipur Finale) and clear parallel ownership across Dev Kumar Sharma, Abhay Gupta, Ayushi Sehgal, and Saket Jain. Close: Every figure traceable to a page. Every formula reproducible. Every investment decision owned by a human.",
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


def render_slides(pdf_path: Path, png_dir: Path, jpg_dir: Path, scale: float = 2.0) -> tuple[list[Path], list[Path]]:
    import pypdfium2 as pdfium  # Apache-2.0 / BSD-3 (zero AGPL)

    for d in (png_dir, jpg_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    doc = pdfium.PdfDocument(str(pdf_path))
    pngs: list[Path] = []
    jpgs: list[Path] = []
    t0 = time.perf_counter()
    for idx in range(len(doc)):
        page = doc[idx]
        w, h = page.get_size()
        if idx == 0:
            print(f"Vector PDF page 1 size: {w:.2f} x {h:.2f} pt (ratio {w/h:.4f})")
        bitmap = page.render(scale=scale)
        pil_img = bitmap.to_pil().convert("RGB")
        png_path = png_dir / f"slide_{idx + 1:02d}.png"
        jpg_path = jpg_dir / f"slide_{idx + 1:02d}.jpg"
        pil_img.save(png_path, format="PNG", optimize=True)
        # subsampling=0 (4:4:4 chroma) at q=86 preserves razor-sharp UI text at ~2.5 MB total!
        pil_img.save(jpg_path, format="JPEG", quality=86, subsampling=0, optimize=True)
        pngs.append(png_path)
        jpgs.append(jpg_path)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print(f"PDFium 12-page 1920x1080 render benchmark: {elapsed_ms:.0f} ms total ({elapsed_ms/len(doc):.1f} ms/page)")
    doc.close()
    return pngs, jpgs


def build_mobile_jpeg_pdf(jpg_paths: list[Path], out_pdf: Path, w_pt: float = 960.0, h_pt: float = 540.0) -> None:
    """Build a minimal PDF 1.4 directly wrapping exact 4:4:4 JPEG bytes (/DCTDecode) with zero SMasks/shaders."""
    from PIL import Image

    objects: list[bytes] = []
    # Object 1: Catalog, Object 2: Pages
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"")  # placeholder for Pages

    page_ids: list[int] = []
    for idx, jp in enumerate(jpg_paths, start=1):
        raw_jpg = jp.read_bytes()
        with Image.open(jp) as im:
            pw, ph = im.size
        img_id = len(objects) + 1
        img_obj = (
            f"<< /Type /XObject /Subtype /Image /Width {pw} /Height {ph} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(raw_jpg)} >>\nstream\n"
        ).encode("ascii") + raw_jpg + b"\nendstream"
        objects.append(img_obj)

        content = f"q {w_pt:.2f} 0 0 {h_pt:.2f} 0 0 cm /Im{idx} Do Q\n".encode("ascii")
        cont_id = len(objects) + 1
        cont_obj = f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream"
        objects.append(cont_obj)

        page_id = len(objects) + 1
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w_pt:.2f} {h_pt:.2f}] "
            f"/Resources << /XObject << /Im{idx} {img_id} 0 R >> >> /Contents {cont_id} 0 R >>"
        ).encode("ascii")
        objects.append(page_obj)
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{i} 0 obj\n".encode("ascii"))
        buf.extend(obj)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    out_pdf.write_bytes(bytes(buf))


def build_pptx(slide_imgs: list[Path], pptx_path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for idx, img in enumerate(slide_imgs):
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(
            str(img), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height
        )
        if idx < len(SPEAKER_NOTES):
            slide.notes_slide.notes_text_frame.text = SPEAKER_NOTES[idx]
    prs.save(str(pptx_path))


def audit_pdf(pdf_path: Path, label: str) -> None:
    import pypdfium2 as pdfium

    raw = pdf_path.read_bytes()
    smasks = len(re.findall(rb"/SMask\b", raw))
    shadings = len(re.findall(rb"/Shading\b", raw))
    imgs = len(re.findall(rb"/Subtype\s*/Image\b", raw))
    extgs = len(re.findall(rb"/ExtGState\b", raw))
    doc = pdfium.PdfDocument(str(pdf_path))
    total_chars = 0
    dev_pages = []
    for i, pg in enumerate(doc, 1):
        txt = pg.get_textpage().get_text_range()
        total_chars += len(txt)
        if any("\u0900" <= c <= "\u097f" for c in txt):
            dev_pages.append(i)
    n_pages = len(doc)
    doc.close()
    print(
        f"[{label}] {pdf_path.name}: {len(raw)/1048576:.3f} MB | pages={n_pages} | "
        f"SMask={smasks} | Shading={shadings} | Images={imgs} | ExtGState={extgs} | "
        f"chars={total_chars} | devanagari_pages={dev_pages}"
    )


def main() -> int:
    if not HTML_PATH.exists():
        print(f"Missing {HTML_PATH}", file=sys.stderr)
        return 1

    browser = find_browser()
    print(f"Using browser: {browser}")
    render_pdf(browser, HTML_PATH, PDF_VECTOR_PATH)
    pngs, jpgs = render_slides(PDF_VECTOR_PATH, PNG_DIR, JPG_DIR, scale=2.0)
    build_mobile_jpeg_pdf(jpgs, PDF_MOBILE_PATH)
    build_pptx(jpgs, PPTX_PATH)

    audit_pdf(PDF_VECTOR_PATH, "VECTOR_FINAL")
    audit_pdf(PDF_MOBILE_PATH, "MOBILE_FAST")
    print(f"[PPTX_FINAL] {PPTX_PATH.name}: {PPTX_PATH.stat().st_size/1048576:.3f} MB | slides={len(jpgs)} | notes={len(SPEAKER_NOTES)}")
    for j in jpgs:
        print(f"  - {j.name} ({j.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
