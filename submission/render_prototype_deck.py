"""Build the prototype vector PDF and widescreen image-based PPTX.

Uses Chromium headless, pypdfium2, Pillow and python-pptx.
Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from contextlib import closing, nullcontext
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

SUBMISSION = Path(__file__).resolve().parent
SLIDE_COUNT = 12
# The same six digests used by the CI privacy guard; never store private values.
BASELINE_HASHES = frozenset(
    {
        "42d53ca279f921d20bb431b3fc2ed2493971684ed0791d44f7277efca6c44f87",
        "0a7bde6e155171ee2e8f04c94c2cedba00e75d13c0d903554f11f5942d95a374",
        "617e623fd4c5563f690064c04f9ab2f161be2262da6caba0afc2a86e3c9c9417",
        "4816bd8dacb72ac44be8c7163bbf9ddb33002f3b0a9b50b48fc4b6929d774151",
        "a4bdfb862d34b79c9920d3c21c55bf3d58189457ba6bd3d5c36efb2b781de800",
        "ca5f8c2fa485a39e96941b74f6f646da4a33df4b1170f23c41f076eb326d47cb",
    }
)
DECIMAL_TOKENS = re.compile(r"(?=([0-9]{2,5}\.[0-9]{2}))")


def _verify_text(text: str, label: str) -> None:
    """Fail without logging private values; include grouped-number variants."""
    normalized = unicodedata.normalize("NFKC", text)
    for token, description in (
        ("\ufffd", "replacement glyph"),
        ("\u2014", "em dash"),
        ("Lost" + "_Projects", "personal workspace path"),
    ):
        if token.casefold() in normalized.casefold():
            raise ValueError(f"{label}: prohibited {description}")
    candidates = normalized.replace(",", "")
    if any(
        sha256(match[1].encode("ascii")).hexdigest() in BASELINE_HASHES
        for match in DECIMAL_TOKENS.finditer(candidates)
    ):
        raise ValueError(f"{label}: confidential baseline token detected")


def parse_speaker_notes(manifest_path: Path) -> list[str]:
    """Return each slide's verbatim body, excluding its Markdown heading."""
    manifest = manifest_path.read_text(encoding="utf-8-sig")
    sections = re.findall(
        r"^### Slide ([0-9]{2}):[^\n]*\n(.*?)(?=^#{1,3} |\Z)",
        manifest,
        flags=re.MULTILINE | re.DOTALL,
    )
    if [number for number, _ in sections] != [f"{i:02d}" for i in range(1, SLIDE_COUNT + 1)]:
        raise ValueError("Manifest must contain exactly Slide 01 through Slide 12, in order")
    notes = [body.strip() for _, body in sections]
    if any(not body for body in notes):
        raise ValueError("Every slide must have non-empty speaker notes")
    for index, body in enumerate(notes, start=1):
        _verify_text(body, f"Slide {index} notes")
    return notes


def find_browser() -> Path:
    """Find Chrome, Chromium or Edge, honoring an explicit executable override."""
    override = os.environ.get("CHROME_PATH")
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return candidate.resolve()
        executable = shutil.which(override)
        if executable:
            return Path(executable).resolve()
        raise FileNotFoundError("CHROME_PATH must name an installed browser executable")

    candidates: list[Path] = []
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if base := os.environ.get(variable):
            candidates.extend(
                Path(base) / suffix
                for suffix in (
                    "Google/Chrome/Application/chrome.exe",
                    "Chromium/Application/chrome.exe",
                    "Microsoft/Edge/Application/msedge.exe",
                )
            )
    candidates.extend(
        Path(path)
        for path in (
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
            "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
            "/usr/bin/microsoft-edge",
            "/snap/bin/chromium",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        )
    )
    candidates.extend(
        Path.home() / "Applications" / suffix
        for suffix in (
            "Google Chrome.app/Contents/MacOS/Google Chrome",
            "Chromium.app/Contents/MacOS/Chromium",
            "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        )
    )
    for name in ("google-chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge", "chrome"):
        if executable := shutil.which(name):
            candidates.append(Path(executable))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError("Install Chrome, Chromium or Edge, or set CHROME_PATH")


def render_vector_pdf(browser: Path, html_path: Path, pdf_path: Path) -> None:
    """Print using a fresh profile and fresh output, avoiding stale-file success."""
    if not html_path.is_file():
        raise FileNotFoundError(f"HTML input not found: {html_path}")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    # Keep browser caches and scratch files on the output drive.
    with tempfile.TemporaryDirectory(prefix="auric-browser-", dir=pdf_path.parent) as scratch:
        scratch_path = Path(scratch).resolve()
        draft = scratch_path / "deck.pdf"
        command = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            "--allow-file-access-from-files",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=12000",
            f"--user-data-dir={scratch_path / 'profile'}",
            f"--print-to-pdf={draft}",
            html_path.resolve().as_uri(),
        ]
        environment = {**os.environ, "TMP": scratch, "TEMP": scratch, "TMPDIR": scratch}
        result = subprocess.run(command, capture_output=True, check=False, timeout=120, env=environment)
        if result.returncode or not draft.is_file() or draft.stat().st_size == 0:
            # Browser diagnostics may contain document text or private paths.
            raise RuntimeError(f"Headless PDF rendering failed (exit {result.returncode})")
        verify_pdf(draft)
        draft.replace(pdf_path)


def verify_pdf(pdf_path: Path, expected_pages: int = 12) -> None:
    """Check page count and extracted text; screenshots still need visual review."""
    import pypdfium2 as pdfium

    texts: list[str] = []
    with pdfium.PdfDocument(str(pdf_path)) as document:
        if len(document) != expected_pages:
            raise ValueError(f"Expected {expected_pages} PDF pages, found {len(document)}")
        for index in range(len(document)):
            with closing(document[index]) as page, closing(page.get_textpage()) as text_page:
                text = text_page.get_text_range()
            if not text.strip():
                raise ValueError(f"PDF page {index + 1} has no extractable text")
            _verify_text(text, f"PDF page {index + 1}")
            texts.append(text)
    _verify_text("\n".join(texts), "PDF")


def render_slides_and_pptx(
    pdf_path: Path,
    pptx_path: Path,
    notes: list[str],
    png_dir: Path | None = None,
    scale: float = 2.0,
) -> None:
    """Package full-bleed PNGs with verbatim notes and clean temporary images."""
    import pypdfium2 as pdfium
    from PIL import Image
    from pptx import Presentation
    from pptx.util import Inches

    if len(notes) != SLIDE_COUNT or any(not body.strip() for body in notes):
        raise ValueError("Exactly 12 non-empty speaker notes are required")
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Render scale must be positive and finite")
    for index, body in enumerate(notes, start=1):
        _verify_text(body, f"Slide {index} notes")
    verify_pdf(pdf_path)
    pptx_path.parent.mkdir(parents=True, exist_ok=True)
    image_directory = (
        nullcontext(str(png_dir))
        if png_dir is not None
        else tempfile.TemporaryDirectory(prefix="auric-slides-", dir=pptx_path.parent)
    )
    with image_directory as directory:
        image_root = Path(directory)
        image_root.mkdir(parents=True, exist_ok=True)
        presentation = Presentation()
        presentation.slide_width = Inches(Decimal(40) / Decimal(3))
        presentation.slide_height = Inches(Decimal("7.5"))
        with pdfium.PdfDocument(str(pdf_path)) as document:
            for index in range(len(document)):
                image_path = image_root / f"slide_{index + 1:02d}.png"
                if image_path.resolve() in {pdf_path.resolve(), pptx_path.resolve()}:
                    raise ValueError("Slide image path collides with a deck path")
                with closing(document[index]) as page:
                    width, height = page.get_size()
                    if height <= 0 or not math.isclose(width / height, 16 / 9, rel_tol=0.001):
                        raise ValueError(f"PDF page {index + 1} is not 16:9")
                    with closing(page.render(scale=scale)) as bitmap:
                        source = bitmap.to_pil()
                        with source, source.convert("RGB") as image:
                            image.save(image_path, format="PNG", optimize=True)
                with Image.open(image_path) as image:
                    image.verify()
                slide = presentation.slides.add_slide(presentation.slide_layouts[6])
                slide.shapes.add_picture(
                    str(image_path), 0, 0,
                    width=presentation.slide_width, height=presentation.slide_height,
                )
                slide.notes_slide.notes_text_frame.text = notes[index]
        presentation.save(str(pptx_path))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=SUBMISSION / "prototype_deck.html")
    parser.add_argument("--manifest", type=Path, default=SUBMISSION / "PROTOTYPE_SLIDE_MANIFEST.md")
    parser.add_argument("--pdf-out", type=Path, default=SUBMISSION / "AURIC_AUreka_UC2_Prototype_Deck.pdf")
    parser.add_argument("--pptx-out", type=Path, default=SUBMISSION / "AURIC_AUreka_UC2_Prototype_Deck.pptx")
    parser.add_argument("--png-dir", type=Path, help="Keep slide PNGs in this directory")
    parser.add_argument("--pdf-only", action="store_true", help="Skip PPTX and PNG generation")
    args = parser.parse_args()
    inputs = {args.html.resolve(), args.manifest.resolve()}
    outputs = [args.pdf_out.resolve()]
    if not args.pdf_only:
        outputs.append(args.pptx_out.resolve())
    if inputs.intersection(outputs) or len(set(outputs)) != len(outputs):
        parser.error("Inputs and output files must have distinct paths")
    try:
        notes = parse_speaker_notes(args.manifest)
        # Check dependencies before launching the browser or replacing outputs.
        import pypdfium2  # noqa: F401

        if not args.pdf_only:
            import PIL.Image  # noqa: F401
            import pptx  # noqa: F401

        browser = find_browser()
        render_vector_pdf(browser, args.html, args.pdf_out)
        print(f"Verified vector PDF: {args.pdf_out}")
        if not args.pdf_only:
            render_slides_and_pptx(args.pdf_out, args.pptx_out, notes, args.png_dir)
            print(f"Widescreen PPTX with 12 speaker notes: {args.pptx_out}")
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Render failed: {error}\n")


if __name__ == "__main__":
    main()
