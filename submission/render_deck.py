"""Render submission/deck.html into a 16:9 vector PDF, 1920x1080 slide PNGs, and editable-sized PPTX."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "deck.html"
PDF_PATH = ROOT / "AUreka_UC2_The_Orchestrators.pdf"
PPTX_PATH = ROOT / "AUreka_UC2_The_Orchestrators.pptx"
PNG_DIR = ROOT / "slides_png"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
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
        "--virtual-time-budget=8000",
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
    # 13.333in * 72pt = 960pt wide -> scale=2.0 yields crisp 1920x1080 PNGs
    for idx in range(len(doc)):
        page = doc[idx]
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
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for png in png_paths:
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(
            str(png), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height
        )
    prs.save(str(pptx_path))


def main() -> int:
    if not HTML_PATH.exists():
        print(f"Missing {HTML_PATH}", file=sys.stderr)
        return 1

    browser = find_browser()
    print(f"Using browser: {browser}")
    render_pdf(browser, HTML_PATH, PDF_PATH)
    size_mb = PDF_PATH.stat().st_size / (1024 * 1024)
    print(f"PDF written: {PDF_PATH} ({size_mb:.2f} MB)")

    pngs = render_pngs(PDF_PATH, PNG_DIR, scale=2.0)
    print(f"Rendered {len(pngs)} PNG slides into {PNG_DIR}")
    for p in pngs:
        print(f"  - {p.name} ({p.stat().st_size // 1024} KB)")

    build_pptx_from_pngs(pngs, PPTX_PATH)
    pptx_mb = PPTX_PATH.stat().st_size / (1024 * 1024)
    print(f"PPTX written: {PPTX_PATH} ({pptx_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
