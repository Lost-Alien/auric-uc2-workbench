"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Calculator,
  Database,
  FileSearch,
  GitCompare,
  History,
  Lock,
  Plus,
  RefreshCw,
  Scale,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  acknowledgeProseOverride,
  addComment,
  AuricApiError,
  createDeal,
  getDealBundle,
  getDealRevisions,
  getDealTraceability,
  getHealth,
  listDeals,
  loadDemoSme,
  loadDemoSynthetic,
  loadDemoTonbo,
  overrideField,
  resolveException,
  updateSectionStatus,
  uploadDealDocument,
  type ExportArtifactType,
  type UploadDocumentParams,
} from "@/lib/api";
import { formatExactFieldValue } from "@/lib/format";
import type {
  CalculatedMetricRecord,
  CascadeImpactSummary,
  CreateDealPayload,
  DealBundle,
  DealSummary,
  DocumentRecord,
  EvidenceSelection,
  ExceptionCandidate,
  ExceptionRecord,
  ExtractedFieldRecord,
  HealthStatus,
  RevisionMeta,
  SectionReviewStatus,
  SourceCitation,
  SourceTier,
  TraceabilityReport,
  UserRole,
  WorkbenchTab,
} from "@/lib/types";
import CascadeImpactToast from "./CascadeImpactToast";
import DocumentVaultRail from "./DocumentVaultRail";
import EvidenceRail from "./EvidenceRail";
import TopHeaderBar from "./TopHeaderBar";
import ImageLightboxModal from "./modals/ImageLightboxModal";
import NewDealModal from "./modals/NewDealModal";
import OverrideDrawerModal from "./modals/OverrideDrawerModal";
import AuditTrailTab from "./tabs/AuditTrailTab";
import ExceptionsTab from "./tabs/ExceptionsTab";
import ExtractedFactsTab from "./tabs/ExtractedFactsTab";
import ICNoteTab from "./tabs/ICNoteTab";
import MetricsTab from "./tabs/MetricsTab";
import PolicyBidTab from "./tabs/PolicyBidTab";
import VersionDiffTab from "./tabs/VersionDiffTab";

const TAB_DEFINITIONS: {
  id: WorkbenchTab;
  label: string;
  shortLabel: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: "facts", label: "Extracted Facts", shortLabel: "Facts", icon: Database },
  { id: "metrics", label: "Deterministic Metrics", shortLabel: "Metrics", icon: Calculator },
  { id: "policy", label: "Policy & Bid What-If", shortLabel: "Policy & Bid", icon: Scale },
  { id: "exceptions", label: "Exceptions & Conflicts", shortLabel: "Exceptions", icon: AlertTriangle },
  { id: "ic_note", label: "Draft IC Note", shortLabel: "IC Note", icon: BookOpen },
  { id: "diff", label: "Version Diff", shortLabel: "Diff", icon: GitCompare },
  { id: "audit", label: "Audit Trail", shortLabel: "Audit", icon: History },
];

export default function WorkbenchClient() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [deals, setDeals] = useState<DealSummary[]>([]);
  const [bundle, setBundle] = useState<DealBundle | null>(null);
  const [revisions, setRevisions] = useState<RevisionMeta[]>([]);
  const [activeRevision, setActiveRevision] = useState<number | null>(null);
  const [role, setRole] = useState<UserRole>("REVIEWER");
  const [traceabilityResult, setTraceabilityResult] = useState<{
    key: string;
    report: TraceabilityReport | null;
  } | null>(null);
  const roleRef = useRef<UserRole>(role);
  roleRef.current = role;
  const navigationVersion = useRef(0);

  const dealId = bundle?.deal.deal_id;
  const traceabilityRevision = activeRevision ?? bundle?.deal.active_revision;
  const traceabilityKey = JSON.stringify([dealId, role, traceabilityRevision]);
  const traceability = traceabilityResult?.key === traceabilityKey ? traceabilityResult.report : undefined;

  useEffect(() => {
    if (!dealId) return;
    let cancelled = false;
    void getDealTraceability(dealId, role, traceabilityRevision).then(
      (report) => {
        if (!cancelled) setTraceabilityResult({ key: traceabilityKey, report });
      },
      () => {
        if (!cancelled) setTraceabilityResult({ key: traceabilityKey, report: null });
      }
    );
    return () => {
      cancelled = true;
    };
  }, [dealId, role, traceabilityRevision, traceabilityKey]);

  const [activeTab, setActiveTab] = useState<WorkbenchTab>("facts");
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [globalError, setGlobalError] = useState<string | null>(null);

  // Evidence Rail state
  const [evidenceSelection, setEvidenceSelection] = useState<EvidenceSelection | null>(null);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);

  // Modals & Toasts
  const [overrideTarget, setOverrideTarget] = useState<ExtractedFieldRecord | null>(null);
  const [newDealOpen, setNewDealOpen] = useState(false);
  const [lightboxImage, setLightboxImage] = useState<{
    url: string;
    title: string;
    caption: string;
  } | null>(null);
  const [cascadeToast, setCascadeToast] = useState<CascadeImpactSummary | null>(null);

  // Diff tab pre-selection
  const [diffRange, setDiffRange] = useState<{ from: number | null; to: number | null }>({
    from: null,
    to: null,
  });

  // Upload state
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const tabButtonRefs = useRef<Partial<Record<WorkbenchTab, HTMLButtonElement | null>>>({});

  const refreshHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const h = await getHealth();
      setHealth(h);
      setHealthError(null);
    } catch (err) {
      setHealth(null);
      setHealthError(
        err instanceof AuricApiError
          ? err.detail
          : "FastAPI backend is not reachable."
      );
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const hydrateEvidenceFromBundle = useCallback((nextBundle: DealBundle) => {
    const docMap = new Map(nextBundle.documents.map((d) => [d.doc_id, d]));
    const firstWithCrop = nextBundle.fields.find(
      (f) => f.is_active && f.citation.crop_image_path
    );
    const fallbackField = firstWithCrop || nextBundle.fields.find((f) => f.is_active) || nextBundle.fields[0];
    if (fallbackField) {
      const doc = docMap.get(fallbackField.citation.doc_id);
      setSelectedFieldId(fallbackField.field_id);
      setSelectedDocId(fallbackField.citation.doc_id);
      setEvidenceSelection({
        kind: "FIELD",
        title: fallbackField.field_name,
        subtitle: fallbackField.field_key,
        valueDisplay: formatExactFieldValue(fallbackField.value, fallbackField.unit),
        unit: fallbackField.unit,
        period: fallbackField.period,
        confidence: fallbackField.confidence,
        sourceTier: fallbackField.source_tier,
        confidentiality: doc?.confidentiality,
        validationStatus: fallbackField.validation_status,
        caveat: fallbackField.caveat,
        isStale: doc?.is_stale,
        citation: fallbackField.citation,
        document: doc,
      });
    } else if (nextBundle.documents[0]) {
      const doc = nextBundle.documents[0];
      setSelectedFieldId(null);
      setSelectedDocId(doc.doc_id);
      setEvidenceSelection({
        kind: "DOCUMENT",
        title: doc.file_name,
        subtitle: `${doc.doc_type} · ${doc.page_count} pages`,
        sourceTier: doc.source_tier,
        confidentiality: doc.confidentiality,
        isStale: doc.is_stale,
        citation: {
          doc_id: doc.doc_id,
          file_name: doc.file_name,
          page_number: 1,
          section: doc.doc_type,
          excerpt: `Ingested document (${doc.version_or_date}) from ${doc.source_owner}. SHA-256: ${doc.sha256}`,
          bbox: null,
          crop_image_path: null,
          ocr_engine: doc.is_scanned ? "rapidocr_en" : "pdfplumber",
          retrieved_at: doc.retrieved_at,
        },
        document: doc,
      });
    } else {
      setSelectedFieldId(null);
      setSelectedDocId(null);
      setEvidenceSelection(null);
    }
  }, []);

  const openDeal = useCallback(
    async (dealId: string, targetRole: UserRole, revision?: number) => {
      const requestVersion = ++navigationVersion.current;
      setBusyAction("load_deal");
      setGlobalError(null);
      try {
        const [loadedBundle, revs] = await Promise.all([
          getDealBundle(dealId, targetRole, revision),
          getDealRevisions(dealId),
        ]);
        if (requestVersion !== navigationVersion.current) return;
        setBundle(loadedBundle);
        setRevisions(revs);
        setActiveRevision(revision ?? loadedBundle.deal.active_revision);
        hydrateEvidenceFromBundle(loadedBundle);
      } catch (err) {
        if (requestVersion !== navigationVersion.current) return;
        setGlobalError(
          err instanceof AuricApiError
            ? `HTTP ${err.status}: ${err.detail}`
            : err instanceof Error
            ? err.message
            : "Unable to load deal workspace."
        );
      } finally {
        if (requestVersion === navigationVersion.current) setBusyAction(null);
      }
    },
    [hydrateEvidenceFromBundle]
  );

  // Initial load
  useEffect(() => {
    let mounted = true;
    async function bootstrap() {
      await refreshHealth();
      try {
        const existingDeals = await listDeals();
        if (!mounted) return;
        setDeals(existingDeals);
        if (existingDeals.length > 0) {
          await openDeal(existingDeals[0].deal_id, roleRef.current);
        }
      } catch (err) {
        if (!mounted) return;
        if (err instanceof AuricApiError) {
          setGlobalError(err.detail);
        }
      }
    }
    void bootstrap();
    return () => {
      mounted = false;
    };
  }, [refreshHealth, openDeal]);

  async function refreshDealsList() {
    try {
      const updated = await listDeals();
      setDeals(updated);
    } catch {
      // ignore secondary refresh errors
    }
  }

  async function handleDemoLoad(kind: "tonbo" | "synthetic" | "sme") {
    const requestVersion = ++navigationVersion.current;
    setBusyAction(kind);
    setGlobalError(null);
    setCascadeToast(null);
    try {
      const loaded =
        kind === "tonbo"
          ? await loadDemoTonbo(role)
          : kind === "synthetic"
          ? await loadDemoSynthetic(role)
          : await loadDemoSme(role);
      const revs = await getDealRevisions(loaded.deal.deal_id);
      if (requestVersion !== navigationVersion.current) return;
      setBundle(loaded);
      setRevisions(revs);
      setActiveRevision(loaded.deal.active_revision);
      hydrateEvidenceFromBundle(loaded);
      await refreshDealsList();
      setActiveTab("facts");
    } catch (err) {
      if (requestVersion !== navigationVersion.current) return;
      setGlobalError(
        err instanceof AuricApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Failed to load demo workspace."
      );
    } finally {
      if (requestVersion === navigationVersion.current) setBusyAction(null);
    }
  }

  async function handleCreateDeal(payload: CreateDealPayload) {
    const requestVersion = ++navigationVersion.current;
    setGlobalError(null);
    const created = await createDeal(payload, role);
    const revs = await getDealRevisions(created.deal.deal_id);
    if (requestVersion !== navigationVersion.current) return;
    setBundle(created);
    setRevisions(revs);
    setActiveRevision(created.deal.active_revision);
    hydrateEvidenceFromBundle(created);
    await refreshDealsList();
    setActiveTab("facts");
  }

  async function handleRoleChange(nextRole: UserRole) {
    setRole(nextRole);
    if (bundle) {
      await openDeal(bundle.deal.deal_id, nextRole, activeRevision ?? undefined);
    }
  }

  async function handleSelectRevision(rev: number) {
    if (!bundle) return;
    await openDeal(bundle.deal.deal_id, role, rev);
  }

  async function handleUploadDocument(params: UploadDocumentParams) {
    if (!bundle) return;
    setIsUploading(true);
    setUploadError(null);
    try {
      const updated = await uploadDealDocument(bundle.deal.deal_id, params, role);
      const revs = await getDealRevisions(updated.deal.deal_id);
      setBundle(updated);
      setRevisions(revs);
      setActiveRevision(updated.deal.active_revision);
      hydrateEvidenceFromBundle(updated);
      await refreshDealsList();
    } catch (err) {
      setUploadError(
        err instanceof AuricApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Document upload failed."
      );
      throw err;
    } finally {
      setIsUploading(false);
    }
  }

  async function handleSubmitOverride(payload: {
    field_key: string;
    new_value: string;
    new_source_file: string;
    reason: string;
    actor: string;
  }) {
    if (!bundle) return;
    const res = await overrideField(bundle.deal.deal_id, payload, role);
    const revs = await getDealRevisions(res.bundle.deal.deal_id);
    setBundle(res.bundle);
    setRevisions(revs);
    setActiveRevision(res.bundle.deal.active_revision);
    setCascadeToast(res.impact);
    setDiffRange({ from: res.impact.from_revision, to: res.impact.to_revision });
    await refreshDealsList();
  }

  async function handleResolveException(
    exceptionId: string,
    payload: {
      selected_value: string;
      selected_source: string;
      rationale: string;
      actor: string;
    }
  ) {
    if (!bundle) return;
    const res = await resolveException(bundle.deal.deal_id, exceptionId, payload, role);
    const revs = await getDealRevisions(res.bundle.deal.deal_id);
    setBundle(res.bundle);
    setRevisions(revs);
    setActiveRevision(res.bundle.deal.active_revision);
    setCascadeToast(res.impact);
    setDiffRange({ from: res.impact.from_revision, to: res.impact.to_revision });
    await refreshDealsList();
  }

  async function handleUpdateSectionStatus(
    sectionKey: string,
    status: SectionReviewStatus,
    reason: string
  ) {
    if (!bundle) return;
    const actor = role === "ANALYST" ? "DCM Analyst" : "DCM VP Reviewer";
    const updated = await updateSectionStatus(
      bundle.deal.deal_id,
      sectionKey,
      { status, actor, reason },
      role
    );
    const revs = await getDealRevisions(updated.deal.deal_id);
    setBundle(updated);
    setRevisions(revs);
    setActiveRevision(updated.deal.active_revision);
  }

  async function handleAcknowledgeProse(sectionKey: string, reason: string) {
    if (!bundle) return;
    const requestVersion = navigationVersion.current;
    setBusyAction("acknowledge_prose");
    try {
      const updated = await acknowledgeProseOverride(
        bundle.deal.deal_id,
        sectionKey,
        { actor: "DCM Reviewer", reason },
        role,
        activeRevision ?? bundle.deal.active_revision
      );
      const revs = await getDealRevisions(updated.deal.deal_id).catch(() => null);
      if (requestVersion !== navigationVersion.current) return;
      setBundle(updated);
      setActiveRevision(updated.deal.active_revision);
      setGlobalError(null);
      if (revs) setRevisions(revs);
      await refreshDealsList();
    } finally {
      setBusyAction((previous) => previous === "acknowledge_prose" ? null : previous);
    }
  }

  const refreshAuditAndComments = useCallback(
    async (dealId: string, targetRole: UserRole, revision?: number) => {
      try {
        const refreshed = await getDealBundle(dealId, targetRole, revision);
        setBundle((prev) => {
          if (!prev || prev.deal.deal_id !== dealId) return prev;
          return {
            ...prev,
            comments: refreshed.comments,
            audit_events: refreshed.audit_events,
          };
        });
      } catch {
        // non-blocking secondary sync
      }
    },
    []
  );

  async function handleAddComment(sectionKey: string, body: string) {
    if (!bundle) return;
    const author = role === "ANALYST" ? "DCM Analyst" : "DCM VP Reviewer";
    const created = await addComment(
      bundle.deal.deal_id,
      {
        target_type: "SECTION",
        target_key: sectionKey,
        author,
        body,
      },
      role
    );
    setBundle((prev) =>
      prev ? { ...prev, comments: [...prev.comments, created] } : prev
    );
    await refreshAuditAndComments(
      bundle.deal.deal_id,
      role,
      activeRevision ?? undefined
    );
  }

  const handleBidSimulated = useCallback(() => {
    if (!bundle || role === "AUDITOR") return;
    void refreshAuditAndComments(
      bundle.deal.deal_id,
      role,
      activeRevision ?? undefined
    );
  }, [bundle, role, activeRevision, refreshAuditAndComments]);

  const handleExportComplete = useCallback(
    (artifact: ExportArtifactType) => {
      if (artifact === "docx" || artifact === "pdf") setGlobalError(null);
      if (!bundle || role === "AUDITOR") return;
      void refreshAuditAndComments(
        bundle.deal.deal_id,
        role,
        activeRevision ?? undefined
      );
    },
    [bundle, role, activeRevision, refreshAuditAndComments]
  );

  // Evidence inspection handlers
  const docsById = useMemo(() => {
    const map = new Map<string, DocumentRecord>();
    for (const d of bundle?.documents ?? []) map.set(d.doc_id, d);
    return map;
  }, [bundle]);

  const handleInspectField = useCallback(
    (field: ExtractedFieldRecord) => {
      const doc = docsById.get(field.citation.doc_id);
      setSelectedFieldId(field.field_id);
      setSelectedDocId(field.citation.doc_id);
      setEvidenceSelection({
        kind: "FIELD",
        title: field.field_name,
        subtitle: field.field_key,
        valueDisplay: formatExactFieldValue(field.value, field.unit),
        unit: field.unit,
        period: field.period,
        confidence: field.confidence,
        sourceTier: field.source_tier,
        confidentiality: doc?.confidentiality,
        validationStatus: field.validation_status,
        caveat: field.caveat,
        isStale: doc?.is_stale,
        citation: field.citation,
        document: doc,
      });
    },
    [docsById]
  );

  const handleInspectDocument = useCallback(
    (doc: DocumentRecord) => {
      setSelectedDocId(doc.doc_id);
      setSelectedFieldId(null);
      const matchingFields = (bundle?.fields ?? []).filter(
        (f) => f.citation.doc_id === doc.doc_id
      );
      const firstCropField = matchingFields.find((f) => f.citation.crop_image_path);
      const relatedCitations = matchingFields
        .map((f) => f.citation)
        .filter((c, i, arr) => arr.findIndex((x) => x.page_number === c.page_number && x.section === c.section) === i)
        .slice(0, 8);

      setEvidenceSelection({
        kind: "DOCUMENT",
        title: doc.file_name,
        subtitle: `${doc.doc_type} · ${doc.page_count} pages · ${doc.language.toUpperCase()}`,
        sourceTier: doc.source_tier,
        confidentiality: doc.confidentiality,
        isStale: doc.is_stale,
        citation: firstCropField?.citation ?? {
          doc_id: doc.doc_id,
          file_name: doc.file_name,
          page_number: 1,
          section: doc.doc_type,
          excerpt: `Immutable vault record (${doc.version_or_date}) owned by ${doc.source_owner}. ${matchingFields.length} extracted fact(s) reference this document.`,
          bbox: null,
          crop_image_path: null,
          ocr_engine: doc.is_scanned ? "rapidocr_en" : "pdfplumber",
          retrieved_at: doc.retrieved_at,
        },
        relatedCitations,
        document: doc,
      });
    },
    [bundle]
  );

  const handleInspectMetric = useCallback(
    (metric: CalculatedMetricRecord) => {
      if (!bundle) return;
      const linkedFields: ExtractedFieldRecord[] = [];
      for (const upKey of metric.upstream_keys) {
        const hit = bundle.fields.find((f) => f.field_key === upKey && f.is_active);
        if (hit) linkedFields.push(hit);
      }
      const primary = linkedFields.find((f) => f.citation.crop_image_path) || linkedFields[0];
      const doc = primary ? docsById.get(primary.citation.doc_id) : undefined;
      setSelectedFieldId(primary?.field_id ?? null);
      setSelectedDocId(primary?.citation.doc_id ?? null);
      setEvidenceSelection({
        kind: "METRIC",
        title: metric.metric_name,
        subtitle: `${metric.metric_key} · ${metric.formula}`,
        valueDisplay: `${metric.display_value} (exact: ${metric.result ?? "NULL"})`,
        sourceTier: primary?.source_tier,
        confidentiality: doc?.confidentiality,
        caveat: metric.exception_detail,
        citation: primary?.citation ?? {
          doc_id: "derived",
          file_name: "Deterministic Python Decimal Engine",
          page_number: null,
          section: metric.excel_targets.join(", ") || "Calculated Formula",
          excerpt: `${metric.formula} = ${metric.result ?? "UNAVAILABLE"}`,
          bbox: null,
          crop_image_path: null,
          ocr_engine: "decimal_dag",
          retrieved_at: null,
        },
        relatedCitations: linkedFields.map((f) => f.citation),
        document: doc,
      });
    },
    [bundle, docsById]
  );

  const handleInspectCitation = useCallback(
    (citation: SourceCitation, label: string) => {
      const doc = docsById.get(citation.doc_id);
      setSelectedDocId(citation.doc_id);
      setEvidenceSelection({
        kind: "CITATION",
        title: label,
        subtitle: citation.section || citation.file_name,
        sourceTier: doc?.source_tier,
        confidentiality: doc?.confidentiality,
        isStale: doc?.is_stale,
        citation,
        document: doc,
      });
    },
    [docsById]
  );

  const handleInspectCandidate = useCallback(
    (
      cand: ExceptionCandidate,
      exc: ExceptionRecord,
      matchedField?: ExtractedFieldRecord
    ) => {
      if (matchedField) {
        handleInspectField(matchedField);
        return;
      }
      const doc = cand.doc_id ? docsById.get(String(cand.doc_id)) : undefined;
      setSelectedDocId(cand.doc_id ? String(cand.doc_id) : null);
      setEvidenceSelection({
        kind: "CANDIDATE",
        title: `${exc.target_key} — Conflict Candidate`,
        subtitle: `Tier ${cand.source_tier ?? "?"} · ${cand.file_name || "Source"}`,
        valueDisplay:
          cand.value !== undefined && cand.value !== null
            ? formatExactFieldValue(String(cand.value), String(cand.unit || "TEXT"))
            : null,
        confidence: typeof cand.confidence === "number" ? cand.confidence : undefined,
        sourceTier: (cand.source_tier as SourceTier | undefined) ?? doc?.source_tier,
        confidentiality: doc?.confidentiality,
        isStale: Boolean(cand.is_stale) || doc?.is_stale,
        citation: {
          doc_id: String(cand.doc_id || "candidate"),
          file_name: String(cand.file_name || "Unknown source"),
          page_number: typeof cand.page_number === "number" ? cand.page_number : null,
          section: String(cand.section || exc.category),
          excerpt: exc.summary,
          bbox: null,
          crop_image_path: null,
          ocr_engine: "conflict_gate",
          retrieved_at: cand.retrieved_at ? String(cand.retrieved_at) : null,
        },
        document: doc,
      });
    },
    [docsById, handleInspectField]
  );

  // Keyboard accessible tab navigation (ArrowLeft / ArrowRight / Home / End)
  function handleTabKeyDown(e: React.KeyboardEvent, idx: number) {
    let nextIdx: number | null = null;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % TAB_DEFINITIONS.length;
    else if (e.key === "ArrowLeft")
      nextIdx = (idx - 1 + TAB_DEFINITIONS.length) % TAB_DEFINITIONS.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = TAB_DEFINITIONS.length - 1;

    if (nextIdx !== null) {
      e.preventDefault();
      const targetTab = TAB_DEFINITIONS[nextIdx].id;
      setActiveTab(targetTab);
      const btn = tabButtonRefs.current[targetTab];
      btn?.focus();
      btn?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  const latestRevisionNum = useMemo(() => {
    if (!bundle) return 1;
    const revMax =
      revisions.length > 0
        ? Math.max(...revisions.map((r) => r.revision_id))
        : bundle.deal.active_revision;
    return Math.max(revMax, bundle.deal.active_revision);
  }, [bundle, revisions]);

  const isHistoricalView =
    bundle !== null && activeRevision !== null && activeRevision < latestRevisionNum;

  // Dynamic badge counts for the 7 tabs
  const tabCounts = useMemo(() => {
    if (!bundle) {
      return { facts: 0, metrics: 0, policy: 0, exceptions: 0, ic_note: 0, diff: 0, audit: 0 };
    }
    return {
      facts: bundle.fields.filter((f) => f.is_active || f.validation_status === "CONFLICT").length,
      metrics: bundle.metrics.length,
      policy: bundle.compliance_tests.length,
      exceptions: bundle.exceptions.filter((e) => e.status === "OPEN").length,
      ic_note: bundle.ic_sections.length,
      diff: revisions.length,
      audit: bundle.audit_events.length,
    };
  }, [bundle, revisions.length]);

  const policyFailCount = useMemo(
    () => (bundle?.compliance_tests ?? []).filter((t) => t.status === "FAIL").length,
    [bundle]
  );

  return (
    <div className="min-h-screen lg:h-screen flex flex-col bg-[#F6F2EB] text-[#1D1528] lg:overflow-hidden">
      {/* 1. Top Institutional Header Bar */}
      <TopHeaderBar
        health={health}
        healthLoading={healthLoading}
        healthError={healthError}
        deals={deals}
        bundle={bundle}
        revisions={revisions}
        activeRevision={activeRevision}
        role={role}
        busyAction={busyAction}
        onSelectDeal={(id) => void openDeal(id, role)}
        onSelectRevision={(rev) => void handleSelectRevision(rev)}
        onChangeRole={(nextRole) => void handleRoleChange(nextRole)}
        onLoadTonbo={() => void handleDemoLoad("tonbo")}
        onLoadSynthetic={() => void handleDemoLoad("synthetic")}
        onLoadSme={() => void handleDemoLoad("sme")}
        onOpenNewDeal={() => setNewDealOpen(true)}
        onRefreshHealth={() => void refreshHealth()}
        onExportError={(msg) => setGlobalError(msg)}
        onExportComplete={handleExportComplete}
      />

      {/* Global Alerts: AUDITOR Read-Only Masking Banner / Historical Snapshot / Backend Errors */}
      {role === "AUDITOR" && (
        <div
          role="status"
          className="px-4 py-1.5 bg-[#3B185F] text-white border-b border-white/15 text-xs flex flex-wrap items-center justify-between gap-2"
        >
          <div className="flex items-center gap-2">
            <Lock className="w-3.5 h-3.5 text-[#FDBA8C]" aria-hidden="true" />
            <span>
              <strong>RBAC AUDITOR Mode Active:</strong> Confidential internal fields masked by server &amp; all mutations (overrides, uploads, conflict resolution, section approvals) strictly write-protected.
            </span>
          </div>
          <button
            type="button"
            onClick={() => void handleRoleChange("REVIEWER")}
            className="rounded bg-white/15 hover:bg-white/25 px-2 py-0.5 text-[11px] font-semibold cursor-pointer"
          >
            Switch to REVIEWER (DCM VP)
          </button>
        </div>
      )}

      {isHistoricalView && bundle && (
        <div
          role="status"
          className="px-4 py-1.5 bg-indigo-950 text-indigo-100 border-b border-indigo-400/30 text-xs flex flex-wrap items-center justify-between gap-2"
        >
          <span>
            Viewing immutable historical revision <strong>v{activeRevision}</strong> of{" "}
            <strong>{bundle.deal.issuer_name}</strong> (latest is v{latestRevisionNum}). Historical snapshots are permanently read-only.
          </span>
          <button
            type="button"
            onClick={() => void handleSelectRevision(latestRevisionNum)}
            className="rounded bg-indigo-500 hover:bg-indigo-400 text-white px-2.5 py-0.5 text-[11px] font-semibold cursor-pointer"
          >
            Return to Latest (v{latestRevisionNum})
          </button>
        </div>
      )}

      {globalError && (
        <div
          role="alert"
          className="px-4 py-2 bg-rose-50 border-b border-rose-300 text-xs text-[#9E1F3A] flex items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2 font-medium">
            <ShieldAlert className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{globalError}</span>
          </div>
          <button
            type="button"
            onClick={() => setGlobalError(null)}
            className="text-xs font-bold underline cursor-pointer shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 2. 3-Pane Split Institutional Workbench */}
      <div className="flex-1 flex flex-col lg:flex-row min-h-0 overflow-y-auto lg:overflow-hidden">
        {/* Left Rail (232px): Document Vault & Upload */}
        <DocumentVaultRail
          dealId={bundle?.deal.deal_id ?? null}
          documents={bundle?.documents ?? []}
          selectedDocId={selectedDocId}
          role={role}
          isUploading={isUploading}
          uploadError={uploadError}
          onInspectDocument={handleInspectDocument}
          onUploadDocument={handleUploadDocument}
        />

        {/* Center Main Workbench */}
        <main className="flex-1 min-w-0 flex flex-col min-h-0 bg-[#F6F2EB]">
          {!bundle ? (
            /* Executive Empty-State Launchpad */
            <div className="flex-1 overflow-y-auto auric-scroll p-6 flex items-center justify-center">
              <div className="max-w-2xl w-full rounded-2xl bg-white border border-[#E3DACB] shadow-sm overflow-hidden">
                <div className="px-6 py-5 bg-[#180B29] text-white flex items-center gap-4">
                  <img
                    src="/auric-icon.png"
                    alt="AURIC"
                    width={52}
                    height={52}
                    className="w-13 h-13 rounded-lg border border-[#E5621B]/60 bg-[#261142] object-contain shrink-0"
                  />
                  <div>
                    <div className="text-[10.5px] font-bold uppercase tracking-widest text-[#FDBA8C]">
                      AU Small Finance Bank · AUreka 2026 Track UC2
                    </div>
                    <h1 className="font-serif-display text-2xl font-bold mt-0.5">
                      AURIC IPO Committee Review Workbench
                    </h1>
                    <p className="text-xs text-white/75 mt-1">
                      Three strict boundaries: AI Suggests · Deterministic Python Decimal Computes · Human Reviewer Approves.
                    </p>
                  </div>
                </div>

                <div className="p-6 space-y-5">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("tonbo")}
                      className="text-left rounded-xl border border-[#3B185F]/30 bg-[#F3EFFA]/65 hover:bg-[#F3EFFA] disabled:opacity-50 disabled:cursor-not-allowed p-4 transition-all cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-xs font-bold text-[#3B185F]">
                        <Sparkles className="w-4 h-4 text-[#E5621B]" aria-hidden="true" />
                        Load Tonbo Official Pack
                      </div>
                      <p className="text-[11.5px] text-stone-600 mt-1 leading-relaxed">
                        Ingests real 554-page Tonbo Imaging India Ltd RHP, EN/HI price-band ads, redacted policy, anchor book &amp; Q1 FY27 loss stub guards.
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("synthetic")}
                      className="text-left rounded-xl border border-[#E5621B]/35 bg-amber-50/55 hover:bg-amber-50 disabled:opacity-50 disabled:cursor-not-allowed p-4 transition-all cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-xs font-bold text-[#9A3412]">
                        <RefreshCw className="w-4 h-4 text-[#E5621B]" aria-hidden="true" />
                        Load Synthetic Cascade (₹102→₹99)
                      </div>
                      <p className="text-[11.5px] text-stone-600 mt-1 leading-relaxed">
                        Demonstrates live ₹102 → ₹99 override cascading Market Cap across ₹2,000 Cr threshold, flipping policy PASS → FAIL &amp; preserving v1.
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("sme")}
                      className="text-left rounded-xl border border-[#E3DACB] bg-[#FAF7F2] hover:bg-[#F1EAE0] disabled:opacity-50 disabled:cursor-not-allowed p-4 transition-all cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-xs font-bold text-[#180B29]">
                        <Scale className="w-4 h-4 text-[#0D6E4F]" aria-hidden="true" />
                        Load SME Demo (NSE Emerge)
                      </div>
                      <p className="text-[11.5px] text-stone-600 mt-1 leading-relaxed">
                        Switches policy track to AU Bank Section vii (2-year profitability, 20% free float, &lt;5% holding cap, SME 1.5% Net Worth internal limit).
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => setNewDealOpen(true)}
                      className="text-left rounded-xl border border-[#E3DACB] bg-white hover:bg-[#FAF7F2] disabled:opacity-50 disabled:cursor-not-allowed p-4 transition-all cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-xs font-bold text-[#3B185F]">
                        <Plus className="w-4 h-4" aria-hidden="true" />
                        Create New Unseen IPO
                      </div>
                      <p className="text-[11.5px] text-stone-600 mt-1 leading-relaxed">
                        Start a blank workspace and upload any live judge-supplied RHP PDF, scanned newspaper ad, or snapshot directly in the Left Rail.
                      </p>
                    </button>
                  </div>

                  {busyAction && (
                    <div className="rounded-lg bg-[#FAF7F2] border border-[#E3DACB] px-4 py-2.5 text-xs font-medium text-[#3B185F] flex items-center justify-center gap-2">
                      <RefreshCw className="w-4 h-4 animate-spin" aria-hidden="true" />
                      Loading workspace &amp; computing deterministic DAG...
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <>
              {/* Active Deal Summary Ribbon */}
              <div className="px-4 py-2.5 bg-white border-b border-[#E3DACB] flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h1 className="font-serif-display text-lg font-bold text-[#180B29] truncate">
                      {bundle.deal.issuer_name}
                    </h1>
                    {bundle.deal.symbol && (
                      <span className="rounded bg-[#180B29] text-white font-mono text-[10.5px] font-bold px-2 py-0.5">
                        {bundle.deal.symbol}
                      </span>
                    )}
                    <span className="rounded bg-[#F3EFFA] border border-[#3B185F]/25 text-[#3B185F] text-[10.5px] font-bold px-2 py-0.5">
                      {bundle.deal.segment}
                    </span>
                    <span className="rounded bg-stone-100 border border-stone-200 text-stone-700 font-mono text-[10px] font-semibold px-2 py-0.5">
                      {bundle.deal.offer_structure.replace(/_/g, " ")}
                    </span>
                    {bundle.deal.is_synthetic && (
                      <span className="rounded bg-amber-100 border border-amber-400 text-[#9A3412] text-[10px] font-bold px-2 py-0.5">
                        SYNTHETIC DEMO DATA
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono tabular-nums">
                  <span className="rounded bg-[#FAF7F2] border border-[#E3DACB] px-2 py-1 text-stone-700">
                    Rev <strong>v{activeRevision ?? bundle.deal.active_revision}</strong>
                  </span>
                  <span
                    title="Strict traceability checks citation metadata and compares available PDF text."
                    className={`rounded border px-2 py-1 font-bold ${
                      traceability?.all_passed
                        ? "border-emerald-200 bg-emerald-50 text-[#0D6E4F]"
                        : "border-amber-300 bg-amber-100 text-[#B45309]"
                    }`}
                  >
                    {traceability ? (
                      <>
                        Traceability {Number(traceability.coverage_pct.toFixed(2))}% ({traceability.passed_count}/{traceability.total_material_fields})
                        {!traceability.all_passed && ` · ${traceability.failures.length} failed`}
                        {` · ${traceability.page_text_checked_count} text checked`}
                      </>
                    ) : traceability === null ? "Traceability unavailable" : "Checking traceability…"}
                  </span>
                  <span
                    className={`rounded px-2 py-1 font-bold ${
                      tabCounts.exceptions > 0
                        ? "bg-amber-100 text-[#B45309] border border-amber-300"
                        : "bg-emerald-50 text-[#0D6E4F] border border-emerald-200"
                    }`}
                  >
                    {tabCounts.exceptions} Open Exceptions
                  </span>
                  <span
                    className={`rounded px-2 py-1 font-bold ${
                      policyFailCount > 0
                        ? "bg-rose-50 text-[#9E1F3A] border border-rose-300"
                        : "bg-emerald-50 text-[#0D6E4F] border border-emerald-200"
                    }`}
                  >
                    {policyFailCount} Policy Fail
                  </span>
                </div>
              </div>

              {/* 7-Tab Accessible Tablist */}
              <div className="bg-white border-b border-[#E3DACB] px-2.5">
                <div
                  role="tablist"
                  aria-label="AURIC Workbench Views"
                  className="auric-tablist gap-0.5"
                >
                  {TAB_DEFINITIONS.map((tab, idx) => {
                    const Icon = tab.icon;
                    const selected = activeTab === tab.id;
                    const count = tabCounts[tab.id];
                    const isAlertBadge =
                      (tab.id === "exceptions" && count > 0) ||
                      (tab.id === "policy" && policyFailCount > 0);

                    return (
                      <button
                        key={tab.id}
                        ref={(el) => {
                          tabButtonRefs.current[tab.id] = el;
                        }}
                        id={`tab-${tab.id}`}
                        type="button"
                        role="tab"
                        title={tab.label}
                        aria-selected={selected}
                        tabIndex={selected ? 0 : -1}
                        onClick={() => {
                          setActiveTab(tab.id);
                          tabButtonRefs.current[tab.id]?.scrollIntoView({
                            block: "nearest",
                            inline: "nearest",
                          });
                        }}
                        onKeyDown={(e) => handleTabKeyDown(e, idx)}
                        className={`auric-tab inline-flex items-center gap-1 px-1.5 py-2.5 text-[11px] font-semibold transition-colors whitespace-nowrap cursor-pointer ${
                          selected
                            ? "text-[#3B185F]"
                            : "text-stone-600 hover:text-[#180B29]"
                        }`}
                      >
                        <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                        <span>{tab.shortLabel}</span>
                        <span
                          className={`rounded-full px-1.5 py-0.2 font-mono text-[10px] font-bold tabular-nums ${
                            isAlertBadge
                              ? "bg-[#9E1F3A] text-white"
                              : selected
                              ? "bg-[#3B185F] text-white"
                              : "bg-stone-100 text-stone-600"
                          }`}
                        >
                          {count}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Active Tab Panel Content */}
              <div
                role="tabpanel"
                aria-labelledby={`tab-${activeTab}`}
                className="flex-1 overflow-y-auto auric-scroll p-4"
              >
                {activeTab === "facts" && (
                  <ExtractedFactsTab
                    fields={bundle.fields}
                    selectedFieldId={selectedFieldId}
                    role={role}
                    isHistoricalView={isHistoricalView}
                    onInspectField={handleInspectField}
                    onOpenOverride={(field) => setOverrideTarget(field)}
                  />
                )}

                {activeTab === "metrics" && (
                  <MetricsTab
                    metrics={bundle.metrics}
                    fields={bundle.fields}
                    onInspectInputField={handleInspectField}
                    onInspectMetric={handleInspectMetric}
                  />
                )}

                {activeTab === "policy" && (
                  <PolicyBidTab
                    deal={bundle.deal}
                    complianceTests={bundle.compliance_tests}
                    fields={bundle.fields}
                    role={role}
                    activeRevision={activeRevision ?? bundle.deal.active_revision}
                    onSimulationComplete={handleBidSimulated}
                  />
                )}

                {activeTab === "exceptions" && (
                  <ExceptionsTab
                    exceptions={bundle.exceptions}
                    fields={bundle.fields}
                    activeRevision={activeRevision ?? bundle.deal.active_revision}
                    role={role}
                    isHistoricalView={isHistoricalView}
                    onInspectCandidate={handleInspectCandidate}
                    onResolveException={handleResolveException}
                  />
                )}

                {activeTab === "ic_note" && (
                  <ICNoteTab
                    key={`${bundle.deal.deal_id}-${role}`}
                    sections={bundle.ic_sections}
                    fields={bundle.fields}
                    metrics={bundle.metrics}
                    comments={bundle.comments}
                    anchorRows={bundle.anchor_rows}
                    peerRows={bundle.peer_rows}
                    role={role}
                    isHistoricalView={isHistoricalView}
                    onInspectField={handleInspectField}
                    onInspectMetric={handleInspectMetric}
                    onInspectCitation={handleInspectCitation}
                    onUpdateSectionStatus={handleUpdateSectionStatus}
                    onAcknowledgeProse={handleAcknowledgeProse}
                    onAddComment={handleAddComment}
                  />
                )}

                {activeTab === "diff" && (
                  <VersionDiffTab
                    dealId={bundle.deal.deal_id}
                    revisions={revisions}
                    role={role}
                    initialFromRev={diffRange.from}
                    initialToRev={diffRange.to}
                  />
                )}

                {activeTab === "audit" && (
                  <AuditTrailTab
                    dealId={bundle.deal.deal_id}
                    dealSlug={bundle.deal.symbol || bundle.deal.deal_id}
                    activeRevision={activeRevision ?? bundle.deal.active_revision}
                    events={bundle.audit_events}
                    role={role}
                  />
                )}
              </div>
            </>
          )}
        </main>

        {/* Right Rail (316px): Click-to-Cite Source Evidence Pane */}
        <EvidenceRail
          dealId={bundle?.deal.deal_id ?? null}
          selection={evidenceSelection}
          onOpenLightbox={(url, title, caption) =>
            setLightboxImage({ url, title, caption })
          }
          onSelectRelatedCitation={(cit, title) =>
            handleInspectCitation(cit, title)
          }
        />
      </div>

      {/* Institutional Footer Strip */}
      <footer className="bg-[#180B29] text-white/70 border-t border-white/10 px-4 py-1.5 text-[10.5px] flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5">
          <FileSearch className="w-3 h-3 text-[#E5621B]" aria-hidden="true" />
          <strong className="text-white/90">The Orchestrators</strong> · AUreka 2026 Track UC2 · Copyright (c) Dev Kumar Sharma
        </span>
        <span className="text-[#FDBA8C] font-medium">
          Decision-Support Only · Every Figure Traceable · Every Decision Human-Owned
        </span>
        <span className="font-mono text-white/55">
          Permissive OSS Stack (Apache-2.0 / MIT / BSD)
        </span>
      </footer>

      {/* Modals & Live Cascade Toast */}
      <OverrideDrawerModal
        field={overrideTarget}
        documents={bundle?.documents ?? []}
        activeRevision={activeRevision ?? bundle?.deal.active_revision ?? 1}
        role={role}
        onClose={() => setOverrideTarget(null)}
        onSubmitOverride={handleSubmitOverride}
      />

      <NewDealModal
        open={newDealOpen}
        onClose={() => setNewDealOpen(false)}
        onCreateDeal={handleCreateDeal}
      />

      <ImageLightboxModal
        image={lightboxImage}
        onClose={() => setLightboxImage(null)}
      />

      <CascadeImpactToast
        impact={cascadeToast}
        onDismiss={() => setCascadeToast(null)}
        onInspectDiff={(fromRev, toRev) => {
          setDiffRange({ from: fromRev, to: toRev });
          setActiveTab("diff");
          setCascadeToast(null);
        }}
      />
    </div>
  );
}
