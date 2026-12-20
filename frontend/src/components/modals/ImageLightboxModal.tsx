"use client";

import { useEffect, useRef, useState } from "react";
import { ExternalLink, X, ZoomIn, ZoomOut } from "lucide-react";

interface ImageLightboxModalProps {
  image: {
    url: string;
    title: string;
    caption: string;
  } | null;
  onClose: () => void;
}

export default function ImageLightboxModal({
  image,
  onClose,
}: ImageLightboxModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [zoom, setZoom] = useState<1 | 1.5 | 2.25>(1);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (image) {
      setZoom(1);
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [image]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    function handleClose() {
      if (dialog) dialog.returnValue = "";
      onClose();
    }

    // Click-outside light-dismiss fallback (pointer bounding-box test per modern-web-guidance: dialog)
    let pressedOutside = false;
    function isOutside(e: PointerEvent) {
      if (!dialog) return false;
      const r = dialog.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    }
    function onPointerDown(e: PointerEvent) {
      pressedOutside = isOutside(e);
    }
    function onPointerUp(e: PointerEvent) {
      if (pressedOutside && isOutside(e)) {
        dialog?.close();
      }
    }

    dialog.addEventListener("close", handleClose);
    dialog.addEventListener("pointerdown", onPointerDown);
    dialog.addEventListener("pointerup", onPointerUp);
    return () => {
      dialog.removeEventListener("close", handleClose);
      dialog.removeEventListener("pointerdown", onPointerDown);
      dialog.removeEventListener("pointerup", onPointerUp);
    };
  }, [onClose]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="lightbox-title"
      className="auric-lightbox w-[min(96vw,1120px)] rounded-xl shadow-2xl"
    >
      {image && (
        <div className="bg-[#0D0816] text-white rounded-2xl border border-white/14 shadow-[0_28px_80px_rgba(3,1,8,0.65)] overflow-hidden flex flex-col max-h-[92vh]">
          <div className="px-4 py-3 border-b border-white/12 bg-white/[0.04] flex items-center justify-between gap-3">
            <div className="min-w-0">
              <h1 id="lightbox-title" className="text-sm font-semibold break-words text-white">
                {image.title}
              </h1>
              <p className="text-[11px] text-white/60 break-words">{image.caption}</p>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              <button
                type="button"
                onClick={() => setZoom((z) => (z === 2.25 ? 1.5 : 1))}
                aria-label="Zoom out"
                className="auric-press rounded-full border border-white/14 bg-white/[0.06] hover:bg-white/[0.14] p-1.5 text-white cursor-pointer"
              >
                <ZoomOut className="w-4 h-4" aria-hidden="true" />
              </button>
              <span className="font-mono text-xs px-1.5 tabular-nums text-white/85">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => (z === 1 ? 1.5 : 2.25))}
                aria-label="Zoom in"
                className="auric-press rounded-full border border-white/14 bg-white/[0.06] hover:bg-white/[0.14] p-1.5 text-white cursor-pointer"
              >
                <ZoomIn className="w-4 h-4" aria-hidden="true" />
              </button>
              <a
                href={image.url}
                target="_blank"
                rel="noopener noreferrer"
                title="Open full PNG in new tab"
                className="auric-press rounded-full border border-white/14 bg-white/[0.06] hover:bg-white/[0.14] p-1.5 ml-1 text-white"
              >
                <ExternalLink className="w-4 h-4" aria-hidden="true" />
              </a>
              <button
                type="button"
                autoFocus
                onClick={() => dialogRef.current?.close()}
                aria-label="Close evidence lightbox"
                className="auric-press rounded-full border border-white/14 bg-white/[0.1] hover:bg-white/[0.2] p-1.5 ml-1 text-white cursor-pointer"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-auto auric-scroll-dark bg-[#120B1E] p-4 flex items-start justify-center">
            <img
              src={image.url}
              alt={image.title}
              style={{
                width: zoom === 1 ? "auto" : `${zoom * 100}%`,
                maxWidth: zoom === 1 ? "100%" : "none",
              }}
              className="rounded-xl border border-white/12 bg-white shadow-2xl"
            />
          </div>
        </div>
      )}
    </dialog>
  );
}
