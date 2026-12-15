"""Zero-AGPL PDF Page Renderer, Evidence Cropper & Cached RapidOCR Engine.

Uses ONLY permissive Apache-2.0 / MIT / BSD components:
  - pypdfium2 (PDFium) for fast page rasterization and coordinate-accurate crops
  - Pillow + OpenCV (headless) for highlight boxes and optional contrast cleanup
  - rapidocr_onnxruntime (Apache-2.0 PP-OCRv4) with SQLite SHA-256 caching
  - Optional multimodal VLM fallback for low-confidence (< 0.75) OCR crops
    strictly gated by confidentiality tier (never sends internal docs to public APIs).

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from rapidocr_onnxruntime import RapidOCR

from app.contracts.schemas import ConfidentialityTier
from app.llm.provider import ConfidentialityViolationError, LLMProvider
from app.storage.db import AuricStore

_OCR_ENGINE: RapidOCR | None = None
_OCR_FAST_ENGINE: RapidOCR | None = None
_LOW_CONFIDENCE_THRESHOLD = 0.75
_STATUTORY_ZOOM_RE = re.compile(
    r"floor\s*price\s*is|cap\s*price\s*is|at\s*floor\s*price|at\s*cap\s*price|"
    r"weighted\s*average\s*return|post-?\s*offer\s*market\s*cap|employee\s*discount|"
    r"price\s*band\s*[:\-]|p/e\s*ratio",
    re.I,
)


def _get_ocr_engine(fast: bool = False) -> RapidOCR:
    """Lazy-init singleton RapidOCR PP-OCRv4 engine to avoid repeated ONNX model loads."""
    global _OCR_ENGINE, _OCR_FAST_ENGINE
    if fast:
        if _OCR_FAST_ENGINE is None:
            _OCR_FAST_ENGINE = RapidOCR(det_limit_side_len=960)
        return _OCR_FAST_ENGINE
    if _OCR_ENGINE is None:
        _OCR_ENGINE = RapidOCR(
            det_limit_side_len=1600,
            det_box_thresh=0.35,
            det_unclip_ratio=1.8,
        )
    return _OCR_ENGINE


def compute_sha256(path: Path | str) -> str:
    """Compute lowercase 64-char SHA-256 digest of a file in streaming chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _render_page_pil(pdf_path: Path, page_number: int, scale: float = 2.0, max_dim: int = 3200) -> Image.Image:
    """Render 1-based physical PDF page to an RGB PIL Image using pypdfium2."""
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        total = len(doc)
        if page_number < 1 or page_number > total:
            raise ValueError(f"Invalid page_number={page_number} for PDF with {total} pages: {pdf_path.name}")
        page = doc[page_number - 1]
        try:
            pt_w, pt_h = page.get_size()
            eff_scale = scale
            longest = max(pt_w, pt_h) * eff_scale
            if longest > max_dim and max(pt_w, pt_h) > 0:
                eff_scale = max_dim / max(pt_w, pt_h)
            bitmap = page.render(scale=eff_scale)
            try:
                return bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()
        finally:
            page.close()
    finally:
        doc.close()


def render_page_crop(
    pdf_path: Path | str,
    page_number: int,
    bbox_norm: list[float] | None,
    out_dir: Path | str,
    scale: float = 2.0,
) -> str:
    """Render 1-based physical PDF page, optionally crop normalized [x0, y0, x1, y1], and save PNG.

    Draws a crisp amber-red highlight rectangle around the exact cited region so
    the reviewer UI can show unambiguous visual provenance.
    """
    src = Path(pdf_path)
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", src.stem)[:48]
    sha_prefix = compute_sha256(src)[:8]
    if bbox_norm and len(bbox_norm) == 4:
        btag = "_".join(f"{int(round(max(0.0, min(1.0, float(v))) * 1000)):04d}" for v in bbox_norm)
        out_path = target_dir / f"{stem}_{sha_prefix}_p{page_number}_crop_{btag}.png"
    else:
        out_path = target_dir / f"{stem}_{sha_prefix}_p{page_number}_full.png"

    if out_path.exists() and out_path.stat().st_size > 0:
        return str(out_path)

    img = _render_page_pil(src, page_number=page_number, scale=scale, max_dim=3000)
    w, h = img.size

    if bbox_norm and len(bbox_norm) == 4:
        x0 = max(0.0, min(1.0, float(bbox_norm[0])))
        y0 = max(0.0, min(1.0, float(bbox_norm[1])))
        x1 = max(x0, min(1.0, float(bbox_norm[2])))
        y1 = max(y0, min(1.0, float(bbox_norm[3])))

        # Add generous contextual padding so row headers and neighbouring columns remain readable.
        pad_x = max(0.04, (x1 - x0) * 0.15)
        pad_y = max(0.035, (y1 - y0) * 0.45)
        cx0 = max(0, int((x0 - pad_x) * w))
        cy0 = max(0, int((y0 - pad_y) * h))
        cx1 = min(w, int((x1 + pad_x) * w))
        cy1 = min(h, int((y1 + pad_y) * h))

        # Guarantee a legible minimum crop window.
        if (cx1 - cx0) < min(w, 320):
            mid_x = (cx0 + cx1) // 2
            cx0 = max(0, mid_x - 180)
            cx1 = min(w, mid_x + 180)
        if (cy1 - cy0) < min(h, 140):
            mid_y = (cy0 + cy1) // 2
            cy0 = max(0, mid_y - 80)
            cy1 = min(h, mid_y + 80)

        cropped = img.crop((cx0, cy0, cx1, cy1)).copy()
        draw = ImageDraw.Draw(cropped)
        hx0 = max(2, int(x0 * w) - cx0 - 3)
        hy0 = max(2, int(y0 * h) - cy0 - 3)
        hx1 = min(cropped.size[0] - 3, int(x1 * w) - cx0 + 3)
        hy1 = min(cropped.size[1] - 3, int(y1 * h) - cy0 + 3)
        # Double-stroked amber/crimson highlight box for print & UI clarity.
        draw.rectangle([hx0, hy0, hx1, hy1], outline=(220, 38, 38), width=3)
        if hx1 - hx0 > 8 and hy1 - hy0 > 8:
            draw.rectangle([hx0 - 2, hy0 - 2, hx1 + 2, hy1 + 2], outline=(245, 158, 11), width=1)
        cropped.save(out_path, format="PNG", optimize=True)
    else:
        img.save(out_path, format="PNG", optimize=True)

    return str(out_path)


def _preprocess_for_ocr(img: Image.Image) -> np.ndarray:
    """Convert PIL RGB to BGR array, applying gentle contrast normalization only if low-contrast."""
    rgb = np.array(img)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    # Apply CLAHE only on faded/low-contrast scans; crisp digital-raster scans stay untouched.
    if float(np.std(gray)) < 38.0:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
    return bgr


def _run_rapidocr_on_image(
    img: Image.Image,
    page_number: int,
    y_offset_px: int = 0,
    full_w: int | None = None,
    full_h: int | None = None,
    fast: bool = False,
) -> list[dict[str, Any]]:
    """Run RapidOCR on a PIL image (full page or vertical strip) and return normalized line records."""
    engine = _get_ocr_engine(fast=fast)
    w = full_w or img.size[0]
    h = full_h or img.size[1]
    arr = _preprocess_for_ocr(img)
    result, _ = engine(arr)
    lines: list[dict[str, Any]] = []
    for item in result or []:
        box, text, conf = item
        cleaned = str(text or "").strip()
        if not cleaned:
            continue
        xs = [float(pt[0]) / w for pt in box]
        ys = [(float(pt[1]) + y_offset_px) / h for pt in box]
        bbox_norm = [
            round(max(0.0, min(1.0, min(xs))), 4),
            round(max(0.0, min(1.0, min(ys))), 4),
            round(max(0.0, min(1.0, max(xs))), 4),
            round(max(0.0, min(1.0, max(ys))), 4),
        ]
        score = round(float(conf), 4)
        lines.append(
            {
                "page_number": page_number,
                "text": cleaned,
                "confidence": score,
                "bbox_norm": bbox_norm,
                "low_confidence": score < _LOW_CONFIDENCE_THRESHOLD,
                "vlm_refined": False,
            }
        )
    return lines


def _refine_line_with_vlm(
    page_img: Image.Image,
    line: dict[str, Any],
    llm_provider: LLMProvider,
    confidentiality: ConfidentialityTier,
) -> dict[str, Any]:
    """Optionally refine a low-confidence OCR line using multimodal VLM while preserving triage flag."""
    if not llm_provider.is_local_airgapped and confidentiality in ("INTERNAL_REDACTED", "RESTRICTED"):
        return line

    w, h = page_img.size
    x0, y0, x1, y1 = line["bbox_norm"]
    cx0 = max(0, int((x0 - 0.02) * w))
    cy0 = max(0, int((y0 - 0.015) * h))
    cx1 = min(w, int((x1 + 0.02) * w))
    cy1 = min(h, int((y1 + 0.015) * h))
    if cx1 <= cx0 or cy1 <= cy0:
        return line

    buf = io.BytesIO()
    page_img.crop((cx0, cy0, cx1, cy1)).save(buf, format="PNG")
    try:
        resp = llm_provider.complete_json(
            system_prompt=(
                "Transcribe the exact text and numbers visible in this scanned document crop. "
                'Return strictly JSON: {"text": "<exact verbatim transcription>"}. '
                "Never guess or invent numbers not visible in the image."
            ),
            user_prompt=f"Initial OCR (low confidence {line['confidence']:.2f}): {line['text']}",
            confidentiality=confidentiality,
            images_png=[buf.getvalue()],
        )
        refined = str(resp.get("text") or "").strip()
        if refined:
            updated = dict(line)
            updated["raw_ocr_text"] = line["text"]
            updated["text"] = refined
            updated["vlm_refined"] = True
            # ALWAYS preserve low_confidence=True for mandatory human triage!
            updated["low_confidence"] = True
            return updated
    except (ConfidentialityViolationError, Exception):
        return line
    return line


def _ocr_single_page(
    pdf_path: Path,
    page_number: int,
    llm_provider: LLMProvider | None,
    confidentiality: ConfidentialityTier,
) -> list[dict[str, Any]]:
    """Run RapidOCR on one PDF page with automatic high-res zoom pass for broadsheet statutory boxes."""
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        page = doc[page_number - 1]
        try:
            pt_w, pt_h = page.get_size()
            is_broadsheet = max(pt_w, pt_h) > 1100.0
            # Standard A4/Letter pages render crisply at 2.0x; huge newspaper broadsheets use fast 0.9x locate + 1.5x statutory strip zoom.
            base_scale = 0.9 if is_broadsheet else 2.0
            bitmap = page.render(scale=base_scale)
            try:
                base_img = bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()

            lines = _run_rapidocr_on_image(base_img, page_number=page_number, fast=is_broadsheet)

            # For tall newspaper broadsheets, auto-detect the compact statutory price-band summary box and re-OCR at sharp 1.5x!
            if is_broadsheet and lines:
                band_ys = [
                    (ln["bbox_norm"][1], ln["bbox_norm"][3])
                    for ln in lines
                    if _STATUTORY_ZOOM_RE.search(ln["text"])
                ]
                if band_ys:
                    # Cluster around median y of statutory box matches so stray header/footer mentions never stretch the strip.
                    mids = sorted((y0 + y1) / 2.0 for y0, y1 in band_ys)
                    med_y = mids[len(mids) // 2]
                    core_ys = [(y0, y1) for y0, y1 in band_ys if abs(((y0 + y1) / 2.0) - med_y) <= 0.14]
                    y_min = max(0.0, min(y0 for y0, _ in core_ys) - 0.035)
                    y_max = min(1.0, max(y1 for _, y1 in core_ys) + 0.04)
                    if (y_max - y_min) > 0.24:
                        y_min = max(0.0, med_y - 0.11)
                        y_max = min(1.0, med_y + 0.11)
                    hi_bmp = page.render(scale=1.5)
                    try:
                        hi_img = hi_bmp.to_pil().convert("RGB")
                    finally:
                        hi_bmp.close()
                    hw, hh = hi_img.size
                    py0 = int(y_min * hh)
                    py1 = int(y_max * hh)
                    if py1 > py0 + 40:
                        strip = hi_img.crop((0, py0, hw, py1))
                        zoom_lines = _run_rapidocr_on_image(
                            strip,
                            page_number=page_number,
                            y_offset_px=py0,
                            full_w=hw,
                            full_h=hh,
                            fast=False,
                        )
                        if zoom_lines:
                            # Replace ONLY coarse lines that spatially overlap a sharper zoom line;
                            # preserve non-overlapped high-confidence coarse lines so no banner line is ever dropped.
                            def _overlaps_any_zoom(coarse_ln: dict[str, Any]) -> bool:
                                cx0, cy0, cx1, cy1 = coarse_ln["bbox_norm"]
                                cmid_y = (cy0 + cy1) / 2.0
                                for zln in zoom_lines:
                                    zx0, zy0, zx1, zy1 = zln["bbox_norm"]
                                    zmid_y = (zy0 + zy1) / 2.0
                                    if abs(cmid_y - zmid_y) <= 0.007 and min(cx1, zx1) > max(cx0, zx0):
                                        return True
                                return False

                            kept = [
                                ln
                                for ln in lines
                                if not (
                                    y_min <= (ln["bbox_norm"][1] + ln["bbox_norm"][3]) / 2.0 <= y_max
                                    and (_overlaps_any_zoom(ln) or ln["confidence"] < 0.85)
                                )
                            ]
                            lines = kept + zoom_lines
                            lines.sort(key=lambda ln: (ln["bbox_norm"][1], ln["bbox_norm"][0]))

            # Optional multimodal VLM fallback for low-confidence numeric/key lines (capped at 5/page).
            if llm_provider is not None and getattr(llm_provider, "provider_name", "offline_mock") != "offline_mock":
                can_call = llm_provider.is_local_airgapped or confidentiality == "PUBLIC"
                if can_call:
                    refined_count = 0
                    for idx, ln in enumerate(lines):
                        if ln["low_confidence"] and refined_count < 5 and len(ln["text"]) >= 4:
                            if re.search(r"\d", ln["text"]) or _STATUTORY_ZOOM_RE.search(ln["text"]):
                                lines[idx] = _refine_line_with_vlm(base_img, ln, llm_provider, confidentiality)
                                refined_count += 1
            return lines
        finally:
            page.close()
    finally:
        doc.close()


def ocr_pdf_pages(
    pdf_path: Path | str,
    pages: list[int] | None = None,
    store: AuricStore | None = None,
    llm_provider: LLMProvider | None = None,
    confidentiality: ConfidentialityTier = "PUBLIC",
) -> list[dict[str, Any]]:
    """OCR specified 1-based pages of a PDF using RapidOCR with SHA-256 SQLite caching.

    Returns a flat list of per-line dicts:
      ``{page_number, text, confidence, bbox_norm, low_confidence, vlm_refined}``.
    Cached hits return in < 0.05s without invoking RapidOCR.
    """
    src = Path(pdf_path)
    file_sha = compute_sha256(src)

    doc = pdfium.PdfDocument(str(src))
    try:
        total_pages = len(doc)
    finally:
        doc.close()

    if total_pages == 0:
        return []

    target_pages = (
        sorted({p for p in pages if 1 <= p <= total_pages})
        if pages is not None
        else list(range(1, total_pages + 1))
    )
    if not target_pages:
        return []

    cached_payload: dict[str, Any] = {}
    cached_pages: dict[str, list[dict[str, Any]]] = {}
    if store is not None:
        existing = store.get_ocr_cache(file_sha)
        if isinstance(existing, dict) and isinstance(existing.get("pages"), dict):
            cached_payload = existing
            cached_pages = existing["pages"]

    cache_dirty = False
    output_lines: list[dict[str, Any]] = []
    for pno in target_pages:
        pkey = str(pno)
        if pkey in cached_pages:
            page_lines = cached_pages[pkey]
        else:
            page_lines = _ocr_single_page(
                pdf_path=src,
                page_number=pno,
                llm_provider=llm_provider,
                confidentiality=confidentiality,
            )
            cached_pages[pkey] = page_lines
            cache_dirty = True
        output_lines.extend(page_lines)

    if store is not None and cache_dirty:
        cached_payload["file_name"] = src.name
        cached_payload["page_count"] = total_pages
        cached_payload["pages"] = cached_pages
        store.set_ocr_cache(file_sha, "rapidocr_ppocrv4", cached_payload)

    return output_lines
