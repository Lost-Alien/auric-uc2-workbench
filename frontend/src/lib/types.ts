/**
 * Canonical TypeScript Data Contracts for AURIC (AUreka 2026 Track UC2).
 *
 * 1:1 mirror of backend/app/contracts/schemas.py.
 * All financial values are preserved as exact Decimal strings (never binary float).
 *
 * Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
 */

export type DocType =
  | "RHP"
  | "EXCHANGE_FILING"
  | "PRICE_BAND_AD"
  | "ANCHOR_FILING"
  | "RATING_RATIONALE"
  | "INVESTMENT_POLICY"
  | "CME_EXPOSURE"
  | "PUBLIC_SNAPSHOT"
  | "PREVIOUS_NOTE"
  | "TEMPLATE";

export type SourceTier = 1 | 2 | 3 | 4 | 5 | 6;

export type ConfidentialityTier = "PUBLIC" | "INTERNAL_REDACTED" | "RESTRICTED";
export type IpoSegment = "MAINBOARD" | "SME";
export type OfferStructure = "FRESH_ISSUE" | "OFS_ONLY" | "MIXED_FRESH_AND_OFS";
export type DocumentLanguage = "en" | "hi" | "mixed";

export type ValidationStatus =
  | "EXTRACTED"
  | "NEEDS_REVIEW"
  | "CONFLICT"
  | "VERIFIED"
  | "OVERRIDDEN"
  | "MISSING_CRITICAL"
  | "MISSING_NON_CRITICAL"
  | "NOT_APPLICABLE";

export type ExceptionCategory =
  | "MISSING_FIELD"
  | "MISSING_CRITICAL"
  | "CONFLICTING_VALUE"
  | "STALE_MARKET_DATA"
  | "UNSUPPORTED_CALCULATION"
  | "LOW_CONFIDENCE"
  | "POLICY_BREACH"
  | "POLICY_UNCERTAIN"
  | "RECONCILIATION_DIFF";

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
export type ComplianceStatus = "PASS" | "FAIL" | "CONDITIONAL" | "MANUAL_REVIEW" | "NOT_APPLICABLE";
export type EvidenceTag = "EXTRACTED" | "CALCULATED" | "AI_NARRATIVE" | "HUMAN_REVIEW";
export type SectionReviewStatus = "DRAFT" | "NEEDS_RE_REVIEW" | "APPROVED" | "REJECTED";
export type UserRole = "ANALYST" | "REVIEWER" | "AUDITOR";
export type ActorRole = UserRole | "SYSTEM";

export type CalcExceptionStatus =
  | "OK"
  | "DIV_BY_ZERO"
  | "NEG_DENOM"
  | "PERIOD_MISMATCH"
  | "MISSING_INPUT";

export type AuditAction =
  | "DEAL_CREATED"
  | "DOC_INGESTED"
  | "FIELD_EXTRACTED"
  | "FIELD_OVERRIDDEN"
  | "CONFLICT_RESOLVED"
  | "METRIC_RECOMPUTED"
  | "POLICY_TESTED"
  | "SECTION_APPROVED"
  | "PROSE_OVERRIDE_ACKNOWLEDGED"
  | "COMMENT_ADDED"
  | "EXPORT_GENERATED"
  | "BID_SIMULATED"
  | "REVISION_CREATED";

export type FieldCategory =
  | "issuer"
  | "issue"
  | "financial"
  | "valuation"
  | "market"
  | "risk"
  | "objects"
  | "anchor"
  | "exposure"
  | "governance";

export type FieldUnit =
  | "INR"
  | "INR_CR"
  | "INR_LAKH"
  | "INR_MILLION"
  | "SHARES"
  | "PCT"
  | "X"
  | "TEXT"
  | "DATE"
  | "RATING"
  | "DAYS"
  | "COUNT";

export type CommentTargetType =
  | "FIELD"
  | "METRIC"
  | "POLICY"
  | "SECTION"
  | "EXCEPTION"
  | "DEAL";

// ---------------------------------------------------------------------------
// 1. Document Metadata & Source Citation
// ---------------------------------------------------------------------------

export interface DocumentRecord {
  doc_id: string;
  deal_id: string;
  file_name: string;
  stored_path: string;
  doc_type: DocType;
  source_tier: SourceTier;
  language: DocumentLanguage;
  version_or_date: string;
  retrieved_at: string | null;
  source_owner: string;
  confidentiality: ConfidentialityTier;
  sha256: string;
  page_count: number;
  is_scanned: boolean;
  is_stale: boolean;
  ingested_at: string;
}

export interface SourceCitation {
  doc_id: string;
  file_name: string;
  page_number: number | null;
  section: string;
  excerpt: string;
  bbox: number[] | null;
  crop_image_path: string | null;
  ocr_engine: string | null;
  retrieved_at: string | null;
}

// ---------------------------------------------------------------------------
// 2. Five Brief-Mandated Output Record Objects
// ---------------------------------------------------------------------------

export interface ExtractedFieldRecord {
  field_id: string;
  deal_id: string;
  revision_id: number;
  field_key: string;
  field_name: string;
  category: FieldCategory;
  raw_value: string | null;
  value: string | null;
  unit: FieldUnit;
  period: string;
  period_months: number | null;
  source_tier: SourceTier;
  citation: SourceCitation;
  confidence: number;
  validation_status: ValidationStatus;
  evidence?: EvidenceTag;
  is_active: boolean;
  is_mandatory: boolean;
  criticality: "CRITICAL" | "NON_CRITICAL";
  original_field_id: string | null;
  caveat: string | null;
}

export interface MetricInputMeta {
  value?: string | null;
  unit?: string;
  source?: string;
  field_id?: string;
  file_name?: string;
  page_number?: number | null;
  [key: string]: unknown;
}

export interface CalculatedMetricRecord {
  metric_id: string;
  deal_id: string;
  revision_id: number;
  metric_key: string;
  metric_name: string;
  result: string | null;
  display_value: string;
  formula: string;
  excel_formula_hint: string;
  inputs: Record<string, MetricInputMeta>;
  upstream_keys: string[];
  period: string;
  unit: string;
  exception_status: CalcExceptionStatus;
  exception_detail: string | null;
  excel_targets: string[];
  affected_sections: string[];
}

export interface ComplianceTestRecord {
  test_id: string;
  deal_id: string;
  revision_id: number;
  rule_key: string;
  rule_name: string;
  policy_version: string;
  policy_clause: string;
  operator: string;
  threshold: string;
  actual_value: string | null;
  limit_amount: string | NoneOrString;
  current_utilisation: string | null;
  proposed_addition: string | null;
  post_bid_utilisation: string | null;
  headroom: string | null;
  pre_bid_headroom?: string | null;
  status: ComplianceStatus;
  auto_blocked_reason: string | null;
  upstream_keys: string[];
  reviewer_note: string | null;
}

type NoneOrString = string | null;

export interface ICNoteSection {
  section_id: string;
  deal_id: string;
  revision_id: number;
  section_key: string;
  section_name: string;
  order_index: number;
  verified_facts: string[];
  calculated_facts: string[];
  narrative: string;
  prose_numeric_verified: boolean;
  unverified_tokens: string[];
  prose_override_acknowledged?: boolean;
  prose_override_rationale?: string | null;
  sources: SourceCitation[];
  reviewer_status: SectionReviewStatus;
  stale_reason: string | null;
  is_applicable: boolean;
}

export interface AuditEvent {
  event_id: string;
  deal_id: string;
  version: number;
  actor: string;
  actor_role: ActorRole;
  action: AuditAction;
  target_type: string;
  target_key: string;
  source_file: string | null;
  page_or_section: string | null;
  before_value: string | null;
  after_value: string | null;
  reason: string;
  timestamp: string;
}

// ---------------------------------------------------------------------------
// 3. Supporting Entities
// ---------------------------------------------------------------------------

export interface ExceptionCandidate {
  field_id?: string;
  source_tier?: number;
  source_tier_label?: string;
  file_name?: string;
  doc_id?: string;
  doc_type?: string;
  page_number?: number | null;
  section?: string;
  value?: string | null;
  raw_value?: string | null;
  unit?: string;
  confidence?: number;
  validation_status?: string;
  retrieved_at?: string | null;
  is_stale?: boolean;
  [key: string]: unknown;
}

export interface ExceptionRecord {
  exception_id: string;
  deal_id: string;
  revision_id: number;
  category: ExceptionCategory;
  severity: Severity;
  target_key: string;
  summary: string;
  candidates: ExceptionCandidate[];
  suggested_tier1_id: string | null;
  status: "OPEN" | "RESOLVED" | "ACKNOWLEDGED";
  resolved_by: string | null;
  selected_value: string | null;
  selected_source: string | null;
  resolution_rationale: string | null;
  resolved_at: string | null;
}

export interface ReviewerComment {
  comment_id: string;
  deal_id: string;
  revision_id: number;
  target_type: CommentTargetType;
  target_key: string;
  author: string;
  author_role: UserRole;
  body: string;
  created_at: string;
}

export interface AnchorInvestorRow {
  sr_no: number;
  investor_name: string;
  category: "MUTUAL_FUND" | "INSURANCE" | "FPI" | "AIF" | "OTHER";
  shares_allocated: number;
  pct_of_anchor: string;
  allocation_price: string;
  amount_inr: string;
  page_number: number;
}

export interface PeerCompanyRow {
  company_name: string;
  face_value: string | null;
  eps_diluted: string | null;
  pe_ratio: string | null;
  ronw_pct: string | null;
  nav_per_share: string | null;
  page_number: number | null;
}

export interface BidSimulationRequest {
  proposed_application_cr: string;
  expected_qib_oversubscription_x: string;
  existing_au_shares: number;
  existing_industry_group_allotment_cr: string;
  existing_mainboard_pipeline_cr: string;
  existing_equity_portfolio_cr: string;
  existing_sme_pipeline_cr: string;
  offer_price_override?: string | null;
}

export interface BidSimulationResult {
  is_deal_eligible: boolean;
  blocking_reasons: string[];
  blockers?: string[];
  offer_price_used: string;
  lot_size: number;
  proposed_application_cr: string;
  expected_oversubscription_x: string;
  expected_allotment_cr: string;
  lot_floored_allotment_shares: number;
  lot_floored_allotment_cr: string;
  post_allotment_bank_holding_pct: string;
  bank_holding_cap_pct: string;
  bank_holding_pass: boolean;
  industry_group_post_allotment_cr: string;
  industry_group_pass: boolean;
  mainboard_or_sme_limit_cr: string;
  mainboard_or_sme_headroom_before_cr: string;
  mainboard_or_sme_headroom_after_cr: string;
  max_valid_allotment_cr: string;
  max_valid_application_cr: string;
  stop_loss_trigger_price: string;
}

export interface FlippedRuleSummary {
  rule_key?: string;
  rule_name?: string;
  from_status?: string;
  to_status?: string;
  before_actual?: string;
  after_actual?: string;
  [key: string]: string | undefined;
}

export interface CascadeImpactSummary {
  trigger_key: string;
  from_revision: number;
  to_revision: number;
  recomputed_metrics: string[];
  retested_rules: string[];
  flipped_rules: FlippedRuleSummary[];
  flagged_excel_cells: string[];
  flagged_ic_sections: string[];
  preserved_approved_sections: string[];
}

export interface DealSummary {
  deal_id: string;
  issuer_name: string;
  symbol: string;
  segment: IpoSegment;
  offer_structure: OfferStructure;
  is_tech_led: boolean;
  is_synthetic: boolean;
  active_revision: number;
  policy_version: string;
  created_at: string;
  updated_at: string;
}

export interface DealBundle {
  deal: DealSummary;
  documents: DocumentRecord[];
  fields: ExtractedFieldRecord[];
  metrics: CalculatedMetricRecord[];
  compliance_tests: ComplianceTestRecord[];
  exceptions: ExceptionRecord[];
  ic_sections: ICNoteSection[];
  anchor_rows: AnchorInvestorRow[];
  peer_rows: PeerCompanyRow[];
  comments: ReviewerComment[];
  audit_events: AuditEvent[];
}

// ---------------------------------------------------------------------------
// 4. API Endpoint Payloads & UI Selection Models
// ---------------------------------------------------------------------------

export interface HealthStatus {
  status: string;
  llm_provider: string;
  is_local_airgapped: boolean;
  libreoffice_available: boolean;
  official_pack_present: boolean;
}

export interface RevisionMeta {
  revision_id: number;
  created_at: string;
}

export interface DiffEntry {
  [key: string]: unknown;
}

export interface DealDiffResponse {
  from_revision: number;
  to_revision: number;
  field_diffs: DiffEntry[];
  metric_diffs: DiffEntry[];
  policy_diffs: DiffEntry[];
  section_diffs: DiffEntry[];
}

export interface CreateDealPayload {
  issuer_name: string;
  symbol: string;
  segment: IpoSegment;
  offer_structure: OfferStructure;
  is_tech_led: boolean;
}

export interface OverrideRequestPayload {
  field_key: string;
  new_value: string;
  new_source_file: string;
  reason: string;
  actor: string;
}

export interface OverrideResponse {
  bundle: DealBundle;
  impact: CascadeImpactSummary;
  audit_event: AuditEvent;
}

export interface ResolveExceptionPayload {
  selected_value: string;
  selected_source: string;
  selected_field_id?: string;
  rationale: string;
  actor: string;
}

export interface ResolveExceptionResponse {
  bundle: DealBundle;
  impact: CascadeImpactSummary;
}

export interface UpdateSectionStatusPayload {
  status: SectionReviewStatus;
  actor: string;
  reason: string;
}

export interface AddCommentPayload {
  target_type: CommentTargetType;
  target_key: string;
  author: string;
  body: string;
}

export interface AcknowledgeProsePayload {
  actor: string;
  reason: string;
}

export interface TraceabilityFailure {
  field_id: string;
  field_key: string;
  doc_id: string;
  page_number: number | null;
  reasons: string[];
  match_ratio: number | null;
}

export interface TraceabilityReport {
  total_material_fields: number;
  passed_count: number;
  coverage_pct: number;
  all_passed: boolean;
  page_text_checked_count: number;
  failures: TraceabilityFailure[];
}

export type WorkbenchTab =
  | "brief"
  | "facts"
  | "metrics"
  | "policy"
  | "exceptions"
  | "ic_note"
  | "diff"
  | "audit";

export interface EvidenceSelection {
  kind: "FIELD" | "DOCUMENT" | "CITATION" | "METRIC" | "CANDIDATE";
  title: string;
  subtitle?: string;
  valueDisplay?: string | null;
  unit?: string;
  period?: string;
  confidence?: number;
  sourceTier?: SourceTier;
  confidentiality?: ConfidentialityTier;
  validationStatus?: ValidationStatus;
  caveat?: string | null;
  isStale?: boolean;
  citation: SourceCitation;
  relatedCitations?: SourceCitation[];
  document?: DocumentRecord;
}
