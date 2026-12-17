/**
 * Typed FastAPI Client for AURIC — IPO Committee Review Workbench.
 *
 * Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
 */

import type {
  AcknowledgeProsePayload,
  AddCommentPayload,
  BidSimulationRequest,
  BidSimulationResult,
  CreateDealPayload,
  DealBundle,
  DealDiffResponse,
  DealSummary,
  DocType,
  DocumentLanguage,
  ConfidentialityTier,
  HealthStatus,
  OverrideRequestPayload,
  OverrideResponse,
  ResolveExceptionPayload,
  ResolveExceptionResponse,
  ReviewerComment,
  RevisionMeta,
  SourceTier,
  TraceabilityReport,
  UpdateSectionStatusPayload,
  UserRole,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export class AuricApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(`HTTP ${status}: ${detail}`);
    this.name = "AuricApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const payload = await res.json();
      if (typeof payload?.detail === "string") {
        return payload.detail;
      }
      if (typeof payload?.detail?.message === "string") {
        return payload.detail.message;
      }
      if (Array.isArray(payload?.detail)) {
        return payload.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            const loc = Array.isArray(item.loc) ? item.loc.join(".") : "";
            return loc ? `${loc}: ${item.msg || "Invalid value"}` : item.msg || "Validation error";
          })
          .join(" | ");
      }
      if (typeof payload?.message === "string") {
        return payload.message;
      }
      return JSON.stringify(payload);
    }
    const text = await res.text();
    return text || res.statusText || "Request failed";
  } catch {
    return res.statusText || "Request failed";
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  role?: UserRole
): Promise<T> {
  const headers = new Headers(options.headers);
  if (role) {
    headers.set("X-User-Role", role);
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unable to reach AURIC backend API";
    throw new AuricApiError(
      0,
      `Backend unreachable at ${API_BASE} (${message}). Start FastAPI server to continue.`
    );
  }

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new AuricApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export async function getHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/api/health");
}

export function getBankBaselines(role: UserRole): Promise<Record<string, string>> {
  return requestJson<Record<string, string>>("/api/config/baselines", {}, role);
}

export async function listDeals(): Promise<DealSummary[]> {
  return requestJson<DealSummary[]>("/api/deals");
}

export async function loadDemoTonbo(role: UserRole): Promise<DealBundle> {
  return requestJson<DealBundle>("/api/deals/demo/tonbo", { method: "POST" }, role);
}

export async function loadDemoSynthetic(role: UserRole): Promise<DealBundle> {
  return requestJson<DealBundle>("/api/deals/demo/synthetic", { method: "POST" }, role);
}

export async function loadDemoSme(role: UserRole): Promise<DealBundle> {
  return requestJson<DealBundle>("/api/deals/demo/sme", { method: "POST" }, role);
}

export async function createDeal(
  payload: CreateDealPayload,
  role: UserRole
): Promise<DealBundle> {
  return requestJson<DealBundle>(
    "/api/deals",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    role
  );
}

export async function getDealBundle(
  dealId: string,
  role: UserRole,
  revision?: number
): Promise<DealBundle> {
  const qs = revision !== undefined ? `?revision=${encodeURIComponent(revision)}` : "";
  return requestJson<DealBundle>(`/api/deals/${encodeURIComponent(dealId)}${qs}`, {}, role);
}

export async function getDealRevisions(dealId: string): Promise<RevisionMeta[]> {
  return requestJson<RevisionMeta[]>(
    `/api/deals/${encodeURIComponent(dealId)}/revisions`
  );
}

export function getDealTraceability(
  dealId: string,
  role: UserRole,
  revision?: number | null
): Promise<TraceabilityReport> {
  const qs = revision == null ? "" : `?revision=${encodeURIComponent(revision)}`;
  return requestJson<TraceabilityReport>(
    `/api/deals/${encodeURIComponent(dealId)}/traceability${qs}`,
    {},
    role
  );
}

export async function getDealDiff(
  dealId: string,
  fromRev: number,
  toRev: number,
  role: UserRole
): Promise<DealDiffResponse> {
  return requestJson<DealDiffResponse>(
    `/api/deals/${encodeURIComponent(dealId)}/diff?from_rev=${encodeURIComponent(fromRev)}&to_rev=${encodeURIComponent(toRev)}`,
    {},
    role
  );
}

export interface UploadDocumentParams {
  file: File;
  doc_type: DocType;
  source_tier: SourceTier;
  confidentiality: ConfidentialityTier;
  language: DocumentLanguage;
  version_or_date: string;
  source_owner: string;
  retrieved_at?: string;
}

export async function uploadDealDocument(
  dealId: string,
  params: UploadDocumentParams,
  role: UserRole
): Promise<DealBundle> {
  const formData = new FormData();
  formData.append("file", params.file);
  formData.append("doc_type", params.doc_type);
  formData.append("source_tier", String(params.source_tier));
  formData.append("confidentiality", params.confidentiality);
  formData.append("language", params.language);
  formData.append("version_or_date", params.version_or_date);
  formData.append("source_owner", params.source_owner);
  if (params.retrieved_at && params.retrieved_at.trim()) {
    formData.append("retrieved_at", params.retrieved_at.trim());
  }
  return requestJson<DealBundle>(
    `/api/deals/${encodeURIComponent(dealId)}/documents`,
    {
      method: "POST",
      body: formData,
    },
    role
  );
}

export async function overrideField(
  dealId: string,
  payload: OverrideRequestPayload,
  role: UserRole
): Promise<OverrideResponse> {
  return requestJson<OverrideResponse>(
    `/api/deals/${encodeURIComponent(dealId)}/override`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    role
  );
}

export async function resolveException(
  dealId: string,
  exceptionId: string,
  payload: ResolveExceptionPayload,
  role: UserRole
): Promise<ResolveExceptionResponse> {
  return requestJson<ResolveExceptionResponse>(
    `/api/deals/${encodeURIComponent(dealId)}/exceptions/${encodeURIComponent(exceptionId)}/resolve`,
    {
      method: "POST",
      body: JSON.stringify(payload), // Retain the candidate ID when the caller selected a specific source.
    },
    role
  );
}

type BaselineBidFields =
  | "existing_mainboard_pipeline_cr"
  | "existing_equity_portfolio_cr"
  | "existing_sme_pipeline_cr";

export type BidSimulationPayload = Omit<BidSimulationRequest, BaselineBidFields> &
  Partial<Pick<BidSimulationRequest, BaselineBidFields>>;

export async function simulateBid(
  dealId: string,
  payload: BidSimulationPayload,
  role: UserRole,
  revision?: number | null
): Promise<BidSimulationResult> {
  const qs =
    revision !== undefined && revision !== null
      ? `?revision=${encodeURIComponent(revision)}`
      : "";
  return requestJson<BidSimulationResult>(
    `/api/deals/${encodeURIComponent(dealId)}/simulate-bid${qs}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    role
  );
}

export async function updateSectionStatus(
  dealId: string,
  sectionKey: string,
  payload: UpdateSectionStatusPayload,
  role: UserRole
): Promise<DealBundle> {
  return requestJson<DealBundle>(
    `/api/deals/${encodeURIComponent(dealId)}/sections/${encodeURIComponent(sectionKey)}/status`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    role
  );
}

export async function addComment(
  dealId: string,
  payload: AddCommentPayload,
  role: UserRole
): Promise<ReviewerComment> {
  return requestJson<ReviewerComment>(
    `/api/deals/${encodeURIComponent(dealId)}/comments`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    role
  );
}

export function acknowledgeProseOverride(
  dealId: string,
  sectionKey: string,
  payload: AcknowledgeProsePayload,
  role: UserRole,
  revision?: number | null
): Promise<DealBundle> {
  const qs = revision == null ? "" : `?revision=${encodeURIComponent(revision)}`;
  return requestJson<DealBundle>(
    `/api/deals/${encodeURIComponent(dealId)}/sections/${encodeURIComponent(sectionKey)}/acknowledge-prose${qs}`,
    { method: "POST", body: JSON.stringify(payload) },
    role
  );
}

/**
 * Resolve a citation crop_image_path (filename or relative/absolute path) to
 * the backend static crop endpoint.
 */
export function buildCropImageUrl(
  dealId: string,
  cropImagePath: string | null | undefined
): string | null {
  if (!cropImagePath) return null;
  if (cropImagePath.startsWith("http://") || cropImagePath.startsWith("https://")) {
    return cropImagePath;
  }
  const segments = cropImagePath.replace(/\\/g, "/").split("/");
  const filename = segments[segments.length - 1];
  if (!filename) return null;
  return `${API_BASE}/api/deals/${encodeURIComponent(dealId)}/crops/${encodeURIComponent(filename)}`;
}

export type ExportArtifactType =
  | "xlsx"
  | "docx"
  | "pdf"
  | "exceptions.csv"
  | "audit.csv"
  | "audit.json";

export function buildExportUrl(
  dealId: string,
  artifact: ExportArtifactType,
  role: UserRole,
  revision?: number | null
): string {
  const params = new URLSearchParams();
  params.set("role", role);
  if (revision !== undefined && revision !== null) {
    params.set("revision", String(revision));
  }
  return `${API_BASE}/api/deals/${encodeURIComponent(dealId)}/export/${artifact}?${params.toString()}`;
}

function defaultExportFilename(
  slug: string,
  artifact: ExportArtifactType,
  role: UserRole,
  revision?: number | null
): string {
  const safeSlug = (slug || "DEAL").replace(/[^A-Za-z0-9_-]+/g, "_");
  const revTag = revision !== undefined && revision !== null ? `v${revision}` : "latest";
  switch (artifact) {
    case "xlsx":
      return `AURIC_${safeSlug}_${revTag}_${role}_Working.xlsx`;
    case "docx":
      return `AURIC_${safeSlug}_${revTag}_${role}_IC_Note.docx`;
    case "pdf":
      return `AURIC_${safeSlug}_${revTag}_${role}_IC_Note.pdf`;
    case "exceptions.csv":
      return `AURIC_${safeSlug}_${revTag}_Exceptions.csv`;
    case "audit.csv":
      return `AURIC_${safeSlug}_${revTag}_AuditTrail.csv`;
    case "audit.json":
      return `AURIC_${safeSlug}_${revTag}_AuditTrail.json`;
  }
}

function extractDispositionFilename(header: string | null): string | null {
  if (!header) return null;
  const utf8Match = header.match(/filename\*=UTF-8''([^;\s]+)/i);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1]);
    } catch {
      return utf8Match[1];
    }
  }
  const plainMatch = header.match(/filename="?([^";]+)"?/i);
  return plainMatch?.[1]?.trim() || null;
}

/**
 * Fetch an auditable export artifact with X-User-Role header + active revision,
 * then trigger an in-place Blob download without navigating away from AURIC.
 */
export async function downloadExportFile(
  dealId: string,
  artifact: ExportArtifactType,
  role: UserRole,
  revision?: number | null,
  dealSlug?: string
): Promise<{ filename: string }> {
  const qs =
    revision !== undefined && revision !== null
      ? `?revision=${encodeURIComponent(revision)}`
      : "";
  let res: Response;
  try {
    res = await fetch(
      `${API_BASE}/api/deals/${encodeURIComponent(dealId)}/export/${artifact}${qs}`,
      {
        method: "GET",
        headers: {
          "X-User-Role": role,
        },
        cache: "no-store",
      }
    );
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unable to reach AURIC backend API";
    throw new AuricApiError(
      0,
      `Export download failed: backend unreachable at ${API_BASE} (${message}).`
    );
  }

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new AuricApiError(res.status, detail);
  }

  const blob = await res.blob();
  const filename =
    extractDispositionFilename(res.headers.get("content-disposition")) ||
    defaultExportFilename(dealSlug || dealId, artifact, role, revision);

  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  link.style.display = "none";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);

  return { filename };
}
