"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { motion } from "motion/react";
import {
  AlertTriangle,
  BookOpen,
  Calculator,
  Database,
  GitCompare,
  History,
  Lock,
  Plus,
  RefreshCw,
  Scale,
  ClipboardList,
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
import { findSizingConflict, getReviewReadiness } from "@/lib/committee";
import { formatExactFieldValue } from "@/lib/format";
import type {
  BidSimulationResult,
  CalculatedMetricRecord,
  CascadeImpactSummary,
  CreateDealPayload,
  DealBundle,
  DealSummary,
  DocumentRecord,
  DocType,
  EvidenceSelection,
  ExceptionCandidate,
  ExceptionRecord,
  ExtractedFieldRecord,
  HealthStatus,
  RevisionMeta,
  ResolveExceptionPayload,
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
import OverrideDrawerModal, { type OverrideTarget } from "./modals/OverrideDrawerModal";
import AuditTrailTab from "./tabs/AuditTrailTab";
import ExceptionsTab from "./tabs/ExceptionsTab";
import ExtractedFactsTab from "./tabs/ExtractedFactsTab";
import ICBriefTab from "./tabs/ICBriefTab";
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
  { id: "brief", label: "Investment Committee Readout", shortLabel: "IC Brief", icon: ClipboardList },
  { id: "policy", label: "Policy & Bid What-If", shortLabel: "Policy & Bid", icon: Scale },
  { id: "facts", label: "Extracted Facts", shortLabel: "Facts", icon: Database },
  { id: "metrics", label: "Deterministic Metrics", shortLabel: "Metrics", icon: Calculator },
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

  const [activeTab, setActiveTab] = useState<WorkbenchTab>("brief");
  const [tabTarget, setTabTarget] = useState<string | null>(null);
  const [bidSimulation, setBidSimulation] = useState<{ key: string; result: BidSimulationResult } | null>(null);
  const bidResult = bidSimulation?.key === traceabilityKey ? bidSimulation.result : null;
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [globalError, setGlobalError] = useState<string | null>(null);

  const [leftRailCollapsed, setLeftRailCollapsed] = useState(false);
  const [rightRailCollapsed, setRightRailCollapsed] = useState(false);
  useEffect(() => {
    if (window.innerWidth < 1360) setRightRailCollapsed(true);
  }, []);
  const [uploadRequest, setUploadRequest] = useState(0);
  const [uploadDocType, setUploadDocType] = useState<DocType>("RHP");
  function openUpload(docType: DocType = "RHP") {
    setUploadDocType(docType);
    setLeftRailCollapsed(false);
    setUploadRequest((value) => value + 1);
  }
  const tablistRef = useRef<HTMLDivElement>(null);
  const tabPanelRef = useRef<HTMLDivElement>(null);
  const tabButtonRefs = useRef<Partial<Record<WorkbenchTab, HTMLButtonElement | null>>>({});
  function navigateTab(tab: WorkbenchTab, target: string | null = null) {
    setTabTarget(target);
    setActiveTab(tab);
    if (typeof window !== "undefined" && window.innerWidth < 1360 && (tab === "policy" || tab === "brief")) {
      setRightRailCollapsed(true);
    }
  }
  function updateTabFades() {
    const list = tablistRef.current;
    if (!list) return;
    list.style.setProperty("--fade-start", list.scrollLeft > 2 ? "24px" : "0px");
    list.style.setProperty("--fade-end", list.scrollLeft + list.clientWidth < list.scrollWidth - 2 ? "24px" : "0px");
  }
  useEffect(() => {
    const list = tablistRef.current;
    if (!list) return;
    const observer = new ResizeObserver(updateTabFades);
    observer.observe(list);
    updateTabFades();
    return () => observer.disconnect();
  }, [bundle !== null]);
  useEffect(() => {
    tabButtonRefs.current[activeTab]?.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (tabPanelRef.current) tabPanelRef.current.scrollTop = 0;
    const target = tabTarget ? document.getElementById(tabTarget) : null;
    if (target) {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "nearest" });
    }
  }, [activeTab, tabTarget]);

  // Evidence Rail state
  const [evidenceSelection, setEvidenceSelection] = useState<EvidenceSelection | null>(null);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);

  // Modals & Toasts
  const [overrideTarget, setOverrideTarget] = useState<OverrideTarget | null>(null);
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
      setCascadeToast(null);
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
      navigateTab("brief");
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
    setCascadeToast(null);
    const created = await createDeal(payload, role);
    const revs = await getDealRevisions(created.deal.deal_id);
    if (requestVersion !== navigationVersion.current) return;
    setBundle(created);
    setRevisions(revs);
    setActiveRevision(created.deal.active_revision);
    hydrateEvidenceFromBundle(created);
    await refreshDealsList();
    navigateTab("brief");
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
    payload: ResolveExceptionPayload
  ) {
    if (!bundle || role !== "REVIEWER" || isHistoricalView) return;
    const res = await resolveException(bundle.deal.deal_id, exceptionId, payload, role);
    const revs = await getDealRevisions(res.bundle.deal.deal_id);
    setBundle(res.bundle);
    setRevisions(revs);
    setActiveRevision(res.bundle.deal.active_revision);
    setCascadeToast(res.impact);
    setDiffRange({ from: res.impact.from_revision, to: res.impact.to_revision });
    if (payload.selected_field_id) {
      const candidate = bundle.fields.find((field) => field.field_id === payload.selected_field_id);
      const saved = res.bundle.fields.find((field) => field.is_active && field.field_key === res.impact.trigger_key);
      if (candidate && saved && (
        candidate.citation.doc_id !== saved.citation.doc_id ||
        candidate.citation.page_number !== saved.citation.page_number ||
        candidate.citation.excerpt !== saved.citation.excerpt ||
        candidate.citation.crop_image_path !== saved.citation.crop_image_path
      )) {
        setGlobalError("The review saved the selected value and source name. The active fact still cites its original document. Verify the selected source before circulating exports.");
      }
    }
    await refreshDealsList();
  }

  async function handleUpdateSectionStatus(
    sectionKey: string,
    status: SectionReviewStatus,
    reason: string
  ) {
    if (!bundle || role !== "REVIEWER" || isHistoricalView) return;
    const actor = "DCM VP Reviewer";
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

  const handleBidSimulated = useCallback((result: BidSimulationResult) => {
    setBidSimulation({ key: traceabilityKey, result });
    if (!bundle || role === "AUDITOR") return;
    void refreshAuditAndComments(
      bundle.deal.deal_id,
      role,
      activeRevision ?? undefined
    );
  }, [bundle, role, activeRevision, refreshAuditAndComments, traceabilityKey]);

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
      setRightRailCollapsed(false);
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
      setRightRailCollapsed(false);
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
      setRightRailCollapsed(false);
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
      setRightRailCollapsed(false);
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
      setRightRailCollapsed(false);
      if (matchedField) {
        handleInspectField(matchedField);
        return;
      }
      const doc = cand.doc_id ? docsById.get(String(cand.doc_id)) : undefined;
      setSelectedDocId(cand.doc_id ? String(cand.doc_id) : null);
      setEvidenceSelection({
        kind: "CANDIDATE",
        title: `${exc.target_key}: Conflict Candidate`,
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
          excerpt: typeof cand.excerpt === "string" ? cand.excerpt : "",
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
      navigateTab(targetTab);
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

  // Dynamic tab badge counts
  const tabCounts = useMemo(() => {
    if (!bundle) {
      return { brief: null, facts: 0, metrics: 0, policy: 0, exceptions: 0, ic_note: 0, diff: 0, audit: 0 };
    }
    return {
      brief: null,
      facts: bundle.fields.filter((f) => f.is_active || f.validation_status === "CONFLICT").length,
      metrics: bundle.metrics.length,
      policy: bundle.compliance_tests.length,
      exceptions: bundle.exceptions.filter((e) => e.status === "OPEN").length,
      ic_note: bundle.ic_sections.length,
      diff: revisions.length,
      audit: bundle.audit_events.length,
    };
  }, [bundle, revisions.length]);

  const readiness = useMemo(() => bundle ? getReviewReadiness(bundle) : null, [bundle]);
  const sizingConflict = bundle ? findSizingConflict(bundle.exceptions) : undefined;

  const priceField = bundle?.fields.find((field) => field.field_key === "offer_price_upper" && field.is_active);
  const pendingPrice = bundle?.deal.segment === "MAINBOARD" &&
    bundle.documents.some((doc) => doc.doc_type === "RHP") && bundle.fields.length > 0 &&
    (priceField?.value == null || priceField.value.trim() === "");

  return (
    <div className="auric-wb-canvas min-h-screen lg:h-screen flex flex-col text-[#15121C] lg:overflow-hidden">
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
        onSelectDeal={(id) => {
          if (id !== dealId) navigateTab("brief");
          void openDeal(id, role);
        }}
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
            className="text-xs font-semibold underline cursor-pointer shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 2. 3-Pane Split Institutional Workbench */}
      <div className="flex-1 flex flex-col lg:flex-row min-h-0 overflow-y-auto lg:overflow-hidden">
        {/* Left Rail (232px): Document Vault & Upload */}
        <DocumentVaultRail
          collapsed={leftRailCollapsed}
          onToggleCollapsed={() => setLeftRailCollapsed((value) => !value)}
          uploadRequest={uploadRequest}
          uploadDocType={uploadDocType}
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
        <main className="auric-workspace flex-1 min-w-0 flex flex-col min-h-0">
          {!bundle || !readiness ? (
            /* Executive Obsidian & Porcelain Launchpad */
            <div className="flex-1 overflow-y-auto auric-scroll p-6 flex items-center justify-center">
              <div className="max-w-2xl w-full rounded-3xl bg-white/95 border border-[#E2DCD1] shadow-[0_24px_64px_rgba(21,18,28,0.08)] overflow-hidden">
                <div className="auric-wb-dark-panel relative px-7 py-6 text-white overflow-hidden">
                  <div
                    aria-hidden="true"
                    className="auric-obsidian-ambient pointer-events-none absolute inset-0 opacity-80"
                  />
                  <div className="relative z-10 flex items-center gap-4">
                    <span
                      aria-hidden="true"
                      className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-amber-300/35 bg-gradient-to-br from-[#3B185F] to-[#C2531A] font-serif-display text-2xl font-bold text-white shadow-[0_8px_24px_rgba(194,83,26,0.3)]"
                    >
                      A
                    </span>
                    <div>
                      <div className="font-mono text-[10px] tracking-[0.12em] text-[#F2B58F]">
                        AU Small Finance Bank · AUreka 2026 Track UC2
                      </div>
                      <h1 className="font-serif-display tracking-tight text-2xl sm:text-[1.7rem] font-semibold mt-0.5 leading-tight">
                        IPO Committee Review Workbench
                      </h1>
                      <p className="text-xs text-white/72 mt-1">
                        AI suggests · Deterministic Python Decimal computes · Human reviewer approves.
                      </p>
                    </div>
                  </div>
                </div>

                <div className="p-6 space-y-5">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("tonbo")}
                      className="auric-wb-card-interactive auric-press text-left p-4 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-[13px] font-semibold text-[#3B185F]">
                        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F3EFFA] text-[#C2531A]">
                          <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        Tonbo Official Pack
                      </div>
                      <p className="text-xs text-[#5A5566] mt-2 leading-relaxed">
                        554-page RHP, EN/HI price-band ads, anchor book, and Q1 FY27 loss guards.
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("synthetic")}
                      className="auric-wb-card-interactive auric-press text-left p-4 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-[13px] font-semibold text-[#9A3412]">
                        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-orange-50 text-[#C2531A]">
                          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        Synthetic Cascade (₹102 → ₹99)
                      </div>
                      <p className="text-xs text-[#5A5566] mt-2 leading-relaxed">
                        Live conflict resolution flipping Market Cap below ₹2,000 Cr while preserving v1.
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => void handleDemoLoad("sme")}
                      className="auric-wb-card-interactive auric-press text-left p-4 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-[13px] font-semibold text-[#0D6E4F]">
                        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-[#0D6E4F]">
                          <Scale className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        SME Demo (NSE Emerge)
                      </div>
                      <p className="text-xs text-[#5A5566] mt-2 leading-relaxed">
                        Section vii ruleset: 2-year PAT, 20% free float, &lt; 5% stake, and 1.5% NW limit.
                      </p>
                    </button>

                    <button
                      type="button"
                      disabled={busyAction !== null || role === "AUDITOR"}
                      title={role === "AUDITOR" ? "AUDITOR role is read-only" : undefined}
                      onClick={() => setNewDealOpen(true)}
                      className="auric-wb-card-interactive auric-press text-left p-4 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                    >
                      <div className="flex items-center gap-2 text-[13px] font-semibold text-[#15121C]">
                        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F1EFE9] text-[#3B185F]">
                          <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        Create New Unseen IPO
                      </div>
                      <p className="text-xs text-[#5A5566] mt-2 leading-relaxed">
                        Open a blank workspace and upload any live RHP PDF, ad, or market snapshot.
                      </p>
                    </button>
                  </div>

                  {busyAction && (
                    <div className="rounded-xl bg-[#F6F4EE] border border-[#E2DCD1] px-4 py-2.5 text-xs font-medium text-[#3B185F] flex items-center justify-center gap-2">
                      <RefreshCw className="w-4 h-4 animate-spin" aria-hidden="true" />
                      Loading workspace &amp; computing deterministic DAG...
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <>
              <div className="px-5 py-3.5 bg-white/85 backdrop-blur-md border-b border-[#E6E1D8] flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <h1 className="font-serif-display text-[22px] font-semibold tracking-tight text-[#15121C] leading-tight break-words">
                    {bundle.deal.issuer_name}
                  </h1>
                  <div className="mt-1.5 text-[10.5px] text-[#5A5566] flex flex-wrap items-center gap-1.5">
                    <span className="rounded-full bg-[#F6F4EE] border border-[#E6E1D8] px-2 py-0.5 font-mono font-semibold text-[#3A3545] tabular-nums">
                      {bundle.deal.symbol || "IPO"}
                    </span>
                    <span className="rounded-full bg-[#F3EFFA] px-2 py-0.5 font-semibold text-[#3B185F]">
                      {bundle.deal.segment}
                    </span>
                    <span className="rounded-full bg-[#F6F4EE] border border-[#E6E1D8] px-2 py-0.5 text-[#5A5566]">
                      {bundle.deal.offer_structure.replace(/_/g, " ")}
                    </span>
                    <span className="rounded-full bg-[#F6F4EE] border border-[#E6E1D8] px-2 py-0.5 font-mono tabular-nums text-[#3A3545]">
                      Rev v{activeRevision ?? bundle.deal.active_revision}
                    </span>
                    {bundle.deal.is_synthetic && (
                      <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 font-semibold text-amber-800">
                        SYNTHETIC DEMO DATA
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex items-center justify-end gap-2 flex-wrap shrink-0">
                  <button
                    type="button"
                    onClick={() => navigateTab("brief")}
                    className={`auric-press inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10.5px] font-mono font-semibold tabular-nums cursor-pointer ${
                      readiness.failedRules.length > 0
                        ? "border-rose-200 bg-rose-50 text-rose-800"
                        : readiness.blockerCount > 0
                          ? "border-amber-200 bg-amber-50 text-amber-800"
                          : "border-emerald-200 bg-emerald-50 text-emerald-800"
                    }`}
                  >
                    <span
                      aria-hidden="true"
                      className={`h-1.5 w-1.5 rounded-full ${
                        readiness.failedRules.length > 0
                          ? "bg-rose-600"
                          : readiness.blockerCount > 0
                            ? "bg-amber-600"
                            : "bg-emerald-600"
                      }`}
                    />
                    {readiness.blockerCount} Blockers
                  </button>
                  <span className="rounded-full border border-[#E2DCD1] bg-[#F6F4EE] px-2.5 py-1 font-mono text-[10.5px] tabular-nums text-[#3A3545]">
                    Mandatory {readiness.mandatoryPresent}/{readiness.mandatoryTotal}
                  </span>
                  <span
                    className="rounded-full border border-[#E2DCD1] bg-[#F6F4EE] px-2.5 py-1 font-mono text-[10.5px] tabular-nums text-[#3A3545]"
                    title="Material fields that passed citation checks"
                  >
                    Citations {traceability ? `${traceability.passed_count}/${traceability.total_material_fields}` : traceability === null ? "n/a" : "..."}
                  </span>
                  <button
                    type="button"
                    disabled={role === "AUDITOR"}
                    onClick={() => openUpload()}
                    className="auric-press inline-flex items-center gap-1 rounded-full border border-[#3B185F]/25 bg-white hover:bg-[#F3EFFA] px-3 py-1 text-[11px] font-semibold text-[#3B185F] disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                  >
                    <Plus className="w-3 h-3" aria-hidden="true" />
                    Upload
                  </button>
                </div>
              </div>
              {pendingPrice && (
                <div role="note" className="px-5 py-2.5 border-b border-amber-200/70 bg-[#FAF5E9] text-xs text-[#665028] flex flex-wrap items-center justify-between gap-3">
                  <p className="leading-relaxed">Price band missing from this deal. Add the dated price-band notice or exchange filing to calculate valuation and bid size.</p>
                  <div className="flex gap-2 shrink-0">
                    <button type="button" disabled={role === "AUDITOR"} onClick={() => openUpload("PRICE_BAND_AD")} className="auric-press rounded-full border border-amber-300/70 bg-white px-3 py-1 text-[11px] font-semibold text-[#665028] hover:bg-amber-50 disabled:opacity-40 cursor-pointer">Upload ad</button>
                    <button type="button" disabled={role !== "REVIEWER" || isHistoricalView} title={role !== "REVIEWER" ? "Overrides require REVIEWER role" : undefined} onClick={() => setOverrideTarget(priceField ?? {
                      field_key: "offer_price_upper", field_name: "Upper offer price", value: null, unit: "INR", period: "Not supplied",
                    })} className="auric-press rounded-full bg-[#3B185F] px-3 py-1 text-[11px] font-semibold text-white hover:bg-[#4B2178] disabled:opacity-40 cursor-pointer">Override</button>
                  </div>
                </div>
              )}

              {/* Spring Segmented Pill Tablist */}
              <div className="bg-white/75 backdrop-blur-sm border-b border-[#E6E1D8] px-3.5 py-2">
                <div
                  ref={tablistRef}
                  onScroll={updateTabFades}
                  role="tablist"
                  aria-label="AURIC Workbench Views"
                  className="auric-tablist inline-flex max-w-full items-center gap-1 rounded-full bg-[#EFECE5]/80 p-1 border border-[#E4DFD4]/80"
                >
                  {TAB_DEFINITIONS.map((tab, idx) => {
                    const Icon = tab.icon;
                    const selected = activeTab === tab.id;
                    const count = tabCounts[tab.id];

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
                        aria-controls="workbench-tabpanel"
                        tabIndex={selected ? 0 : -1}
                        onClick={() => {
                          navigateTab(tab.id);
                          if (tab.id === "diff") setCascadeToast(null);
                          tabButtonRefs.current[tab.id]?.scrollIntoView({
                            block: "nearest",
                            inline: "nearest",
                          });
                        }}
                        onKeyDown={(e) => handleTabKeyDown(e, idx)}
                        className={`auric-tab auric-press inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[11px] font-semibold transition-colors whitespace-nowrap cursor-pointer ${
                          selected
                            ? "text-[#3B185F]"
                            : "text-[#5A5566] hover:text-[#15121C]"
                        }`}
                      >
                        {selected && (
                          <motion.span
                            layoutId="wbActiveTab"
                            transition={{ type: "spring", stiffness: 380, damping: 32 }}
                            className="absolute inset-0 rounded-full bg-white shadow-[0_1px_3px_rgba(21,18,28,0.1)] ring-1 ring-[#3B185F]/15"
                          />
                        )}
                        <span className="relative z-10 inline-flex items-center gap-1.5">
                          <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                          <span>{tab.shortLabel}</span>
                          {tab.id === "exceptions" && (count ?? 0) > 0 && (
                            <span className="w-1.5 h-1.5 rounded-full bg-[#C2531A]" aria-hidden="true" />
                          )}
                          {count !== null && (
                            <span className={`font-mono text-[10px] tabular-nums ${selected ? "text-[#3B185F]/75" : "text-[#787185]"}`}>
                              {count}
                            </span>
                          )}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Active Tab Panel Content */}
              <div
                ref={tabPanelRef}
                id="workbench-tabpanel"
                role="tabpanel"
                tabIndex={0}
                aria-labelledby={`tab-${activeTab}`}
                className="flex-1 overflow-y-auto auric-scroll p-4"
              >
                {activeTab === "brief" && (
                  <ICBriefTab
                    bundle={bundle}
                    readiness={readiness}
                    traceability={traceability}
                    revision={activeRevision ?? bundle.deal.active_revision}
                    asOf={revisions.find((revision) => revision.revision_id === activeRevision)?.created_at ?? bundle.deal.updated_at}
                    bidResult={bidResult}
                    onInspectField={handleInspectField}
                    onInspectMetric={handleInspectMetric}
                    onOpenExceptions={(id) => navigateTab("exceptions", id ? `exception-${id}` : null)}
                    onOpenPolicy={(key) => navigateTab("policy", key ? `policy-${key}` : null)}
                    onOpenSizing={() => navigateTab("policy", "bid-sim-heading")}
                    onOpenNote={() => navigateTab("ic_note")}
                  />
                )}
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
                    sizingConflict={sizingConflict}
                    onResolveDispute={() => navigateTab("exceptions", sizingConflict ? `exception-${sizingConflict.exception_id}` : null)}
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
          collapsed={rightRailCollapsed}
          onToggleCollapsed={() => setRightRailCollapsed((value) => !value)}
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
      <footer className="min-h-7 lg:h-7 shrink-0 bg-[#EFECE5]/80 border-t border-[#E4DFD4] text-[10.5px] text-[#5A5566] px-4 flex items-center justify-between gap-3">
        <span>Decision-support only · Human approval required · Zero-AGPL stack · The Orchestrators</span>
        <span className="hidden xl:inline">Copyright (c) Dev Kumar Sharma</span>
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
          navigateTab("diff");
          setCascadeToast(null);
        }}
      />
    </div>
  );
}
