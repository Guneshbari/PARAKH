// @parakh/api
// Backend Transport Types (Exact FastAPI Pydantic Schemas - snake_case)

export type BackendUserRole = 'APPLICANT' | 'REVIEWER' | 'ADMIN';

export type BackendApplicationStatus =
  | 'DRAFT'
  | 'SUBMITTED'
  | 'UNDER_REVIEW'
  | 'ASSESSED'
  | 'MANUAL_REVIEW'
  | 'COMPLETED';

export type BackendRiskLevel = 'LOWER' | 'MODERATE' | 'HIGHER' | 'INSUFFICIENT';

export type BackendReviewOutcomeType =
  | 'REVIEWED'
  | 'ESCALATED'
  | 'ADDITIONAL_INFORMATION_REQUIRED';

export type BackendConsentDataSource =
  | 'PLATFORM'
  | 'FINANCIAL_ACTIVITY'
  | 'UTILITY';

export type BackendSignalSource =
  | 'PLATFORM'
  | 'FINANCIAL_ACTIVITY'
  | 'UTILITY'
  | 'DERIVED'
  | 'BANKING_AGGREGATOR'
  | 'GIG_PLATFORM'
  | 'TELECOM_UTILITY'
  | 'SELF_REPORTED';

// --- Auth & User Transport Models ---

export interface BackendLoginRequest {
  email: string;
  password: string;
}

export interface BackendTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: string;
  email: string;
  role: BackendUserRole;
}

export interface BackendUserCreate {
  email: string;
  password: string;
  role?: BackendUserRole;
}

export interface BackendUserResponse {
  id: string;
  email: string;
  role: BackendUserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// --- Applicant Profile Transport Models ---

export type BackendApplicantSegment = 'GIG_WORKER' | 'STUDENT';

export interface BackendApplicantProfileCreate {
  user_id?: string;
  applicant_segment?: BackendApplicantSegment;
  gig_work_type?: string;
  years_working?: number;
  average_working_days?: number;
  business_or_loan_purpose?: string;
  full_name?: string;
  phone_number?: string;
  city?: string;
  work_type?: string;
  experience_months?: number;
  average_working_days_per_week?: number;
  primary_income_source?: string;
  declared_monthly_income?: number;
  preferred_loan_purpose?: string;
}

export interface BackendApplicantProfileUpdate {
  applicant_segment?: BackendApplicantSegment;
  gig_work_type?: string;
  years_working?: number;
  average_working_days?: number;
  business_or_loan_purpose?: string;
  full_name?: string;
  phone_number?: string;
  city?: string;
  work_type?: string;
  experience_months?: number;
  average_working_days_per_week?: number;
  primary_income_source?: string;
  declared_monthly_income?: number;
  preferred_loan_purpose?: string;
}

export interface BackendApplicantProfileResponse {
  id: string;
  user_id: string;
  applicant_segment?: BackendApplicantSegment;
  gig_work_type?: string | null;
  years_working?: number | null;
  average_working_days?: number | null;
  business_or_loan_purpose?: string | null;
  work_type?: string | null;
  full_name?: string | null;
  phone_number?: string | null;
  city?: string | null;
  experience_months?: number | null;
  average_working_days_per_week?: number | null;
  primary_income_source?: string | null;
  declared_monthly_income?: number | string | null;
  preferred_loan_purpose?: string | null;
  created_at: string;
  updated_at: string;
}

// --- Application Transport Models ---

export interface BackendApplicationCreate {
  applicant_profile_id: string;
  requested_loan_amount: number | string;
  loan_purpose?: string;
  preferred_repayment_period?: number;
}

export interface BackendApplicationUpdate {
  requested_loan_amount?: number | string;
  loan_purpose?: string;
  preferred_repayment_period?: number;
  status?: BackendApplicationStatus;
}

export interface BackendApplicationStatusUpdate {
  status: BackendApplicationStatus;
}

export interface BackendApplicationResponse {
  id: string;
  applicant_profile_id: string;
  requested_loan_amount: number | string;
  loan_purpose?: string | null;
  preferred_repayment_period?: number | null;
  status: BackendApplicationStatus;
  created_at: string;
  updated_at: string;
}

// --- Assessment Transport Models ---

export interface BackendCreditAssessmentResponse {
  id: string;
  application_id: string;
  model_version_id: string;
  credit_score?: number | null;
  score?: number | null;
  risk_probability?: number | string | null;
  risk_level: BackendRiskLevel;
  confidence?: number | string | null;
  debt_to_income?: number | string | null;
  utilization?: number | string | null;
  income_stability?: number | string | null;
  repayment_reliability?: number | string | null;
  assessment_status?: string;
  model_name?: string | null;
  model_version?: string | null;
  key_factors?: string[];
  explanation?: Record<string, any>;
  volatility_profile?: Record<string, any> | null;
  assessed_at: string;
  created_at: string;
}

// --- Financial Signal Transport Models ---

export interface BackendFinancialSignalCreate {
  source: BackendSignalSource;
  average_income?: number | string;
  median_income?: number | string;
  income_volatility?: number | string;
  income_trend?: string;
  active_days?: number;
  payment_regularity?: number | string;
  cashflow_buffer?: number | string;
  existing_obligation?: number | string;
  platform_rating?: number | string;
  repayment_reliability?: number | string;
  signal_metadata?: Record<string, any>;
  telemetry_series?: Record<string, any>;
  measurement_period_start?: string;
  measurement_period_end?: string;
  application_id?: string;
  applicant_profile_id?: string;

  // Legacy/alias fields for compatibility
  average_daily_income?: number | string;
  income_volatility_score?: number | string;
  days_active_per_month?: number;
  total_monthly_turnover?: number | string;
  operating_expenses_ratio?: number | string;
  digital_payment_acceptance_ratio?: number | string;
  raw_signal_metadata?: Record<string, any>;
}

export interface BackendFinancialSignalResponse {
  id: string;
  application_id: string;
  applicant_profile_id?: string | null;
  source: BackendSignalSource;
  average_income?: number | string | null;
  median_income?: number | string | null;
  income_volatility?: number | string | null;
  income_trend?: string | null;
  active_days?: number | null;
  payment_regularity?: number | string | null;
  cashflow_buffer?: number | string | null;
  existing_obligation?: number | string | null;
  platform_rating?: number | string | null;
  repayment_reliability?: number | string | null;
  signal_metadata?: Record<string, any>;
  telemetry_series?: Record<string, any> | null;
  measurement_period_start?: string | null;
  measurement_period_end?: string | null;
  created_at: string;

  // Legacy/alias fields for compatibility
  average_daily_income?: number | string | null;
  income_volatility_score?: number | string | null;
  days_active_per_month?: number | null;
  total_monthly_turnover?: number | string | null;
  operating_expenses_ratio?: number | string | null;
  digital_payment_acceptance_ratio?: number | string | null;
  raw_signal_metadata?: Record<string, any>;
  recorded_at?: string;
}

// --- Consent Transport Models ---

export interface BackendConsentCreate {
  data_source: BackendConsentDataSource;
  purpose: string;
  application_id?: string;
  applicant_profile_id?: string;
  granted?: boolean;
}

export interface BackendConsentResponse {
  id: string;
  application_id?: string | null;
  applicant_profile_id?: string | null;
  data_source: BackendConsentDataSource;
  purpose: string;
  granted: boolean;
  granted_at: string;
  revoked_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendConsentPreferenceItem {
  key: string;
  granted: boolean;
  consented_at?: string | null;
  revoked_at?: string | null;
  updated_at?: string | null;
}

export interface BackendConsentPreferences {
  user_id: string;
  consent_benchmark: boolean;
  consent_realtime: boolean;
  consent_alerts: boolean;
  preferences?: BackendConsentPreferenceItem[];
  updated_at?: string | null;
}

export interface BackendConsentPreferencesUpdate {
  consent_benchmark?: boolean;
  consent_realtime?: boolean;
  consent_alerts?: boolean;
  consentBenchmark?: boolean;
  consentRealtime?: boolean;
  consentAlerts?: boolean;
}

// --- Document Request Transport Models (Phase 1) ---

export type BackendDocumentType =
  | 'BANK_STATEMENT'
  | 'INCOME_PROOF'
  | 'TRANSACTION_STATEMENT'
  | 'BUSINESS_RECORD'
  | 'OTHER';

export type BackendAllowedFileType = 'PDF' | 'XLS' | 'XLSX';

export type BackendDocumentRequestStatus =
  | 'PENDING'
  | 'SUBMITTED'
  | 'REJECTED'
  | 'ACCEPTED';

export interface BackendDocumentRequestNestedCreate {
  document_type: BackendDocumentType;
  description: string;
  allowed_file_types: BackendAllowedFileType[];
}

export interface BackendDocumentRequestCreate {
  application_id?: string;
  review_id?: string | null;
  document_type: BackendDocumentType;
  description: string;
  allowed_file_types: BackendAllowedFileType[];
}

export interface BackendSubmittedDocumentResponse {
  id: string;
  application_id: string;
  document_request_id: string;
  original_filename: string;
  stored_filename: string;
  file_type: string;
  mime_type: string;
  file_size: number;
  uploaded_by: string;
  status?: string;
  created_at: string;
}

export interface BackendDocumentSubmissionResponse {
  status: string;
  request_id: string;
  document_id: string;
  document_type: BackendDocumentType;
  filename: string;
  file_size: number;
  submitted_at: string;
}

export interface BackendDocumentRequestResponse {
  id: string;
  application_id: string;
  review_id?: string | null;
  requested_by: string;
  document_type: BackendDocumentType;
  description: string;
  allowed_file_types: BackendAllowedFileType[];
  status: BackendDocumentRequestStatus;
  reviewer_notes?: string | null;
  created_at: string;
  updated_at: string;
  submitted_document?: BackendSubmittedDocumentResponse | null;
}

export type BackendDocumentReviewDecision = 'ACCEPT' | 'REJECT';

export interface BackendDocumentReviewRequest {
  decision: BackendDocumentReviewDecision;
  notes?: string | null;
}

// --- Review Transport Models ---

export interface BackendReviewOutcomeCreate {
  application_id?: string;
  reviewer_id?: string;
  outcome: BackendReviewOutcomeType;
  notes?: string;
  document_request?: BackendDocumentRequestNestedCreate;
}

export interface BackendReviewOutcomeResponse {
  id: string;
  application_id: string;
  reviewer_id: string;
  outcome: BackendReviewOutcomeType;
  notes?: string | null;
  document_requests?: BackendDocumentRequestResponse[] | null;
  created_at: string;
  updated_at: string;
}

// --- Model Version Transport Models ---

export interface BackendModelVersionCreate {
  model_name: string;
  version: string;
  algorithm?: string;
  description?: string;
  is_active?: boolean;
}

export interface BackendModelVersionResponse {
  id: string;
  model_name: string;
  version: string;
  algorithm?: string | null;
  description?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BackendFairnessAuditRecord {
  y_true: number;
  y_prob: number;
  subgroup: string;
}

export interface BackendFairnessAuditRequest {
  subgroup_field?: string;
  threshold?: number;
  records?: BackendFairnessAuditRecord[];
}

export interface BackendSubgroupFairnessMetrics {
  subgroup_name: string;
  sample_count: number;
  positive_actual_count: number;
  negative_actual_count: number;
  empirical_default_rate: number;
  favorable_prediction_rate: number;
  true_positive_rate?: number | null;
  false_positive_rate?: number | null;
  precision?: number | null;
}

export interface BackendFairnessAuditResponse {
  model_version_id: string;
  model_name: string;
  version: string;
  evaluation_timestamp: string;
  subgroup_field: string;
  threshold: number;
  sample_count: number;
  subgroups: Record<string, BackendSubgroupFairnessMetrics>;
  demographic_parity_ratio?: number | null;
  equal_opportunity_difference?: number | null;
  limitations_disclaimer: string;
  audit_notes: string[];
}

// --- Audit Log Transport Models ---

export interface BackendAuditLogResponse {
  id: string;
  created_at?: string;
  timestamp?: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  user_id?: string | null;
  application_id?: string | null;
  actor_role?: string | null;
  outcome?: string | null;
  metadata?: Record<string, any> | null;
}

// Convenience Type Aliases
export type BackendUser = BackendUserResponse;
export type BackendApplicantProfile = BackendApplicantProfileResponse;
export type BackendApplication = BackendApplicationResponse;
export type BackendAssessment = BackendCreditAssessmentResponse;
export type BackendFinancialSignal = BackendFinancialSignalResponse;
export type BackendConsent = BackendConsentResponse;
export type BackendUnderwriterReview = BackendReviewOutcomeResponse;
export type BackendUnderwriterReviewCreate = BackendReviewOutcomeCreate;
export type BackendDocumentRequest = BackendDocumentRequestResponse;
export type BackendModelVersion = BackendModelVersionResponse;
export type BackendAuditLog = BackendAuditLogResponse;

// --- Portfolio Analytics Transport Models ---

export interface BackendScoreBucket {
  range: string;
  label: string;
  count: number;
  percentage: number;
  risk_tier: string;
}

export interface BackendMonthlyVolume {
  month: string;
  count: number;
  avg_score: number | null;
}

export interface BackendSectorRiskItem {
  sector: string;
  lower_risk: number;
  moderate_risk: number;
  higher_risk: number;
  manual_review: number;
  total: number;
}

export interface BackendPortfolioAnalytics {
  total_applications: number;
  total_applicants: number;
  status_distribution: Record<string, number>;
  risk_distribution: Record<string, number>;
  average_credit_score: number | null;
  average_risk_probability: number | null;
  assessment_completion_rate: number;
  total_assessments: number;
  assessed_applications: number;
  manual_review_applications: number;
  completed_applications: number;
  score_distribution: BackendScoreBucket[];
  monthly_volume: BackendMonthlyVolume[];
  sector_risk: BackendSectorRiskItem[];
  rebound_trajectory?: Array<{
    day: string;
    day_index: number;
    lower_risk?: number | null;
    moderate_risk?: number | null;
    higher_risk?: number | null;
  }>;
}

export interface PortfolioAnalyticsQueryParams {
  start_date?: string;
  end_date?: string;
}

// --- Operational Alert Transport Models ---

export type BackendOperationalAlertStatus = 'OPEN' | 'ACKNOWLEDGED' | 'RESOLVED';
export type BackendOperationalAlertSeverity = 'INFO' | 'WARNING' | 'CRITICAL';
export type BackendOperationalAlertType =
  | 'INSUFFICIENT_DATA_REVIEW'
  | 'ASSESSMENT_FAILURE'
  | 'CONSENT_BLOCKED'
  | 'SYSTEM_HEALTH';

export interface BackendOperationalAlertResponse {
  id: string;
  alert_type: BackendOperationalAlertType;
  severity: BackendOperationalAlertSeverity;
  title: string;
  message: string;
  status: BackendOperationalAlertStatus;
  application_id?: string | null;
  assessment_id?: string | null;
  alert_metadata?: Record<string, any> | null;
  created_at: string;
  resolved_at?: string | null;
}

export type BackendOperationalAlert = BackendOperationalAlertResponse;

// --- P2-10: Global SHAP Feature Importance Transport Models ---

export interface BackendGlobalSHAPFeatureItem {
  feature_name: string;
  mean_abs_shap: number;
  mean_shap: number;
  rank: number;
}

export interface BackendGlobalSHAPResponse {
  model_version_id: string;
  model_version: string;
  model_name: string;
  evaluated_at: string;
  sample_count: number;
  dataset_source: string;
  features: BackendGlobalSHAPFeatureItem[];
}

// =========================================================================
// Student Segment Transport Types
// =========================================================================

export type BackendFundingSourceType =
  | 'SCHOLARSHIP'
  | 'GRANT'
  | 'INTERNSHIP_STIPEND'
  | 'PART_TIME_INCOME'
  | 'FAMILY_SUPPORT'
  | 'OTHER_RECURRING_SUPPORT';

export type BackendFundingFrequency =
  | 'ONE_TIME'
  | 'WEEKLY'
  | 'MONTHLY'
  | 'QUARTERLY'
  | 'SEMESTER'
  | 'ANNUAL';

export type BackendExpenseCategory =
  | 'LIVING'
  | 'EDUCATION'
  | 'LOAN_REPAYMENT'
  | 'OTHER_OBLIGATION';

export type BackendLiquidityType =
  | 'SAVINGS'
  | 'LIQUID_RESERVE'
  | 'FIXED_DEPOSIT_ACCESSIBLE'
  | 'OTHER_RESERVE';

export type BackendEvidenceProvenance =
  | 'SELF_DECLARED'
  | 'DOCUMENT_UPLOADED'
  | 'INDEPENDENTLY_VERIFIED'
  | 'SYNTHETIC_TEST_DATA';

export type BackendVerificationStatus =
  | 'UNVERIFIED'
  | 'PENDING_REVIEW'
  | 'VERIFIED'
  | 'REJECTED';

export interface BackendStudentProfileCreate {
  applicant_profile_id?: string;
  institution_name: string;
  institution_type?: string | null;
  course_or_programme: string;
  degree?: string | null;
  academic_year?: number | null;
  semester?: number | null;
  enrolment_status?: string;
  expected_graduation_date?: string | null;
  city?: string | null;
  expected_repayment_source?: string | null;
}

export interface BackendStudentProfileResponse extends BackendStudentProfileCreate {
  id: string;
  applicant_profile_id: string;
  enrolment_status: string;
  created_at: string;
  updated_at: string;
}

export interface BackendStudentFundingRecordCreate {
  source_type: BackendFundingSourceType;
  provider_or_source: string;
  support_category?: string | null;
  amount: number | string;
  frequency: BackendFundingFrequency;
  start_date?: string | null;
  end_date?: string | null;
  payment_status?: string | null;
  payment_regularity?: string | null;
  expected_continuity?: string | null;
  evidence_reference?: string | null;
  evidence_provenance?: BackendEvidenceProvenance;
  is_active?: boolean;
}

export interface BackendStudentFundingRecordResponse extends BackendStudentFundingRecordCreate {
  id: string;
  student_profile_id: string;
  verification_status: BackendVerificationStatus;
  reviewer_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendStudentExpenseRecordCreate {
  category: BackendExpenseCategory;
  description: string;
  amount: number | string;
  frequency: BackendFundingFrequency;
  is_debt_obligation?: boolean;
  evidence_reference?: string | null;
  evidence_provenance?: BackendEvidenceProvenance;
}

export interface BackendStudentExpenseRecordResponse extends BackendStudentExpenseRecordCreate {
  id: string;
  student_profile_id: string;
  verification_status: BackendVerificationStatus;
  reviewer_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendStudentLiquidityRecordCreate {
  reserve_type: BackendLiquidityType;
  description: string;
  balance: number | string;
  as_of_date?: string | null;
  evidence_reference?: string | null;
  evidence_provenance?: BackendEvidenceProvenance;
}

export interface BackendStudentLiquidityRecordResponse extends BackendStudentLiquidityRecordCreate {
  id: string;
  student_profile_id: string;
  verification_status: BackendVerificationStatus;
  reviewer_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendStudentFinancialSummary {
  student_profile_id: string;
  total_monthly_recurring_support: string | number;
  earned_monthly_income: string | number;
  scholarship_and_grant_monthly: string | number;
  recurring_family_support: string | number;
  other_recurring_support: string | number;
  one_time_funding_total: string | number;
  total_monthly_expenses: string | number;
  monthly_living_expenses: string | number;
  monthly_education_expenses: string | number;
  monthly_debt_obligations: string | number;
  monthly_disposable_funds: string | number;
  total_liquid_reserves: string | number;
  expense_coverage_ratio?: string | number | null;
  obligation_ratio?: string | number | null;
  liquidity_buffer_months?: string | number | null;
  funding_source_concentration?: string | number | null;
  active_funding_source_count: number;
  evidence_completeness_score: string | number;
  evidence_sufficiency?: 'INSUFFICIENT_EVIDENCE' | 'LIMITED_EVIDENCE' | 'SUFFICIENT_EVIDENCE';
  has_eligible_expenses?: boolean;
  has_eligible_recurring_expenses?: boolean;
  has_eligible_liquidity?: boolean;
  eligible_expense_count?: number;
  eligible_recurring_expense_count?: number;
  one_time_expense_total?: string | number;
  stale_liquidity_count?: number;
  missing_date_liquidity_count?: number;
  future_dated_liquidity_count?: number;
  category_verification?: Record<string, { eligible_count: number; verified_count: number; is_verified: boolean }>;
  provenance_breakdown: Record<string, number>;
  verification_breakdown?: Record<string, number>;
  excluded_rejected_counts?: Record<string, number>;
  missing_information: string[];
  profile_completion_percent: number;
}

export interface BackendStudentDossierResponse {
  applicant_profile_id: string;
  user_id: string;
  applicant_segment: BackendApplicantSegment;
  student_profile: BackendStudentProfileResponse;
  funding_records: BackendStudentFundingRecordResponse[];
  expense_records: BackendStudentExpenseRecordResponse[];
  liquidity_records: BackendStudentLiquidityRecordResponse[];
  financial_summary: BackendStudentFinancialSummary;
}

// --- FlexiCredit Multi-Source Income Aggregation (Priority 2) ---

export type BackendIncomeSourceCategory =
  | 'DELIVERY_PLATFORM'
  | 'RIDE_HAILING'
  | 'FREELANCE'
  | 'DAILY_WAGE'
  | 'PART_TIME_EMPLOYMENT'
  | 'OTHER_PLATFORM'
  | 'OTHER';

export type BackendIncomeSourceStatus = 'ACTIVE' | 'INACTIVE';

export type BackendIncomeEventType =
  | 'PAYOUT'
  | 'BONUS'
  | 'INCENTIVE'
  | 'ADJUSTMENT'
  | 'REVERSAL'
  | 'REFUND';

export type BackendIncomeEventStatus =
  | 'PENDING'
  | 'SETTLED'
  | 'DELAYED'
  | 'FAILED'
  | 'REVERSED'
  | 'REFUNDED';

export interface BackendIncomeSourceCreate {
  application_id?: string | null;
  display_name: string;
  source_identifier: string;
  category: BackendIncomeSourceCategory;
  currency?: string;
  provenance?: BackendEvidenceProvenance;
  expected_cadence_days?: number | null;
  evidence_reference?: string | null;
}

export interface BackendIncomeSourceUpdate {
  display_name?: string;
  status?: BackendIncomeSourceStatus;
  expected_cadence_days?: number | null;
  evidence_reference?: string | null;
}

export interface BackendIncomeSourceResponse {
  id: string;
  applicant_profile_id: string;
  application_id?: string | null;
  display_name: string;
  source_identifier: string;
  category: BackendIncomeSourceCategory;
  currency: string;
  status: BackendIncomeSourceStatus;
  provenance: BackendEvidenceProvenance;
  verification_status: BackendVerificationStatus;
  expected_cadence_days?: number | null;
  evidence_reference?: string | null;
  observation_metadata?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface BackendIncomeEventCreate {
  external_event_id?: string | null;
  sequence_discriminator?: string | null;
  event_type?: BackendIncomeEventType;
  status?: BackendIncomeEventStatus;
  gross_amount: string | number;
  currency?: string;
  occurred_at: string;
  settled_at?: string | null;
  earning_period_start?: string | null;
  earning_period_end?: string | null;
  provenance?: BackendEvidenceProvenance;
}

export interface BackendIncomeEventResponse {
  id: string;
  income_source_id: string;
  applicant_profile_id: string;
  external_event_id?: string | null;
  idempotency_key: string;
  event_type: BackendIncomeEventType;
  status: BackendIncomeEventStatus;
  gross_amount: string;
  currency: string;
  normalized_amount?: string | null;
  normalized_currency?: string | null;
  occurred_at_utc: string;
  settled_at_utc?: string | null;
  original_timezone_offset?: string | null;
  provenance: BackendEvidenceProvenance;
  verification_status: BackendVerificationStatus;
  data_quality_flags?: string[] | null;
  created_at: string;
}

export interface BackendIncomeEventIngestResult {
  event: BackendIncomeEventResponse;
  is_duplicate: boolean;
  idempotency_key: string;
}

export interface BackendIncomeSourceBreakdownItem {
  source_id: string;
  display_name: string;
  category: BackendIncomeSourceCategory;
  status: BackendIncomeSourceStatus;
  provenance: BackendEvidenceProvenance;
  verification_status: BackendVerificationStatus;
  settled_gross: string;
  reversals_and_refunds: string;
  net_settled: string;
  pending_amount: string;
  delayed_amount: string;
  event_count: number;
  contribution_percentage: string;
  recurrence_classification: string;
}

export interface BackendIncomeCurrencySummary {
  currency: string;
  income_basis: string;
  total_settled_gross: string;
  total_reversals_and_refunds: string;
  net_settled_income: string;
  pending_payout_amount: string;
  delayed_payout_amount: string;
  failed_payout_amount: string;
  income_event_count: number;
  data_completeness_score: string;
  largest_source_contribution_pct: string;
  source_concentration_hhi: string;
  meaningful_source_count: number;
  single_source_dependency_flag: boolean;
  weekly_totals: Array<{
    week_start: string;
    settled_gross: string;
    reversals_and_refunds: string;
    net_settled: string;
    pending_amount: string;
    delayed_amount: string;
  }>;
  monthly_totals: Array<{
    month: string;
    settled_gross: string;
    reversals_and_refunds: string;
    net_settled: string;
    pending_amount: string;
    delayed_amount: string;
  }>;
  source_breakdown: BackendIncomeSourceBreakdownItem[];
  data_quality_warnings: Array<{
    code: string;
    source_id?: string;
    event_id?: string;
    message: string;
  }>;
}

export interface BackendIncomeSummaryResponse {
  contract_version: string;
  observation_window_start: string;
  observation_window_end: string;
  observation_days: number;
  business_timezone: string;
  primary_currency: string;
  currencies_present: string[];
  currency_limitation?: string | null;
  distinct_active_source_count: number;
  total_source_count: number;
  verified_source_count: number;
  recurrence_classification: string;
  recurrence_confidence?: string | null;
  recurrence_rationale: string;
  recurrence_evidence_basis: Record<string, unknown>;
  primary_summary: BackendIncomeCurrencySummary;
  currency_summaries: Record<string, BackendIncomeCurrencySummary>;
}

// --- FlexiCredit Income Scenario Simulation (Priority 3) ---

export type BackendSimulationHorizon = '1_MONTH' | '3_MONTHS' | '6_MONTHS';
export type BackendProjectionGranularity = 'WEEKLY' | 'MONTHLY';

export interface BackendSimulationRequest {
  application_id?: string | null;
  horizon?: BackendSimulationHorizon;
  granularity?: BackendProjectionGranularity;
  seed?: number;
  fixed_baseline_monthly_override?: string | number | null;
}

export interface BackendScenarioPeriod {
  period_index: number;
  period_label: string;
  projected_earned: string;
  projected_cash_receipts: string;
  cumulative_earned: string;
  cumulative_cash_receipts: string;
  is_gap_period?: boolean;
}

export interface BackendScenarioDetail {
  scenario_type: 'OPTIMISTIC' | 'EXPECTED' | 'STRESS';
  assumption_profile_id: string;
  assumption_version: string;
  seasonal_evidence_basis: string;
  total_projected_earned: string;
  total_projected_cash_receipts: string;
  earned_but_delayed_beyond_horizon: string;
  average_monthly_projected_earned: string;
  payout_delay_days: number;
  income_gaps: Array<{ week_index: number; gap_start: string; gap_end: string; duration_days: number; reason: string }>;
  periods: BackendScenarioPeriod[];
  weekly_periods: BackendScenarioPeriod[];
  monthly_periods: BackendScenarioPeriod[];
  source_projections: Array<{
    source_id: string;
    display_name: string;
    baseline_weekly: string;
    projected_earned: string;
    projected_cash_receipts: string;
  }>;
  explanation: string;
}

export interface BackendSimulationRunResponse {
  id: string;
  applicant_profile_id: string;
  application_id?: string | null;
  status: 'COMPLETED' | 'FAILED';
  horizon: BackendSimulationHorizon;
  granularity: BackendProjectionGranularity;
  seed: number;
  random_algorithm: string;
  engine_version: string;
  assumption_version: string;
  currency: string;
  business_timezone: string;
  observation_window_start: string;
  observation_window_end: string;
  data_sufficiency: 'INSUFFICIENT_DATA' | 'LIMITED_DATA' | 'ADEQUATE_DATA' | 'STRONG_DATA';
  confidence_label: 'LOW' | 'MODERATE' | 'HIGH';
  fixed_baseline_monthly?: string | null;
  optimistic_total_earned?: string | null;
  expected_total_earned?: string | null;
  stress_total_earned?: string | null;
  result_payload?: {
    fixed_monthly_income_baseline: {
      label: string;
      method: string;
      monthly_amount: string;
      horizon_total: string;
      comparisons_vs_scenarios: Record<
        string,
        {
          scenario_total_earned: string;
          fixed_baseline_total: string;
          absolute_difference: string;
          percentage_difference?: string | null;
        }
      >;
    };
    scenarios: Record<'OPTIMISTIC' | 'EXPECTED' | 'STRESS', BackendScenarioDetail>;
    limitations: string[];
  } | null;
  limitations?: string[] | null;
  created_at: string;
}

// --- FlexiCredit Comparison Dashboard & Explainable Reports (Priority 5) ---

export interface BackendFlexiCreditComparisonResponse {
  report_contract_version: string;
  title: string;
  generated_at_utc: string;
  business_timezone: string;
  applicant_reference: string;
  applicant_segment: string;
  is_synthetic_demo: boolean;
  synthetic_label: string;
  currency: string;
  source_identifiers: {
    simulation_run_id?: string | null;
    simulation_created_at?: string | null;
    simulation_engine_version?: string | null;
    simulation_assumption_version?: string | null;
    affordability_assessment_id?: string | null;
    affordability_created_at?: string | null;
    affordability_policy_version?: string | null;
  };
  income_profile_summary: {
    recurrence_classification?: string | null;
    recurrence_rationale?: string | null;
    distinct_active_source_count?: number | null;
    verified_source_count?: number | null;
    pending_payout_amount?: string | null;
    delayed_payout_amount?: string | null;
    weekly_totals?: Array<{ week_start: string; net_settled: string; pending_amount: string }>;
    monthly_totals?: Array<{ month: string; net_settled: string; pending_amount: string }>;
    source_breakdown?: BackendIncomeSourceBreakdownItem[];
  };
  fixed_vs_variable_comparison: {
    fixed_baseline_monthly?: string | null;
    fixed_baseline_method?: string | null;
    fixed_baseline_label?: string | null;
    observed_variable_net_settled?: string | null;
    observed_weekly_mean?: string | null;
    observed_weekly_median?: string | null;
    observed_weekly_cv?: string | null;
    optimistic_monthly_income?: string | null;
    expected_monthly_income?: string | null;
    stress_monthly_income?: string | null;
    expected_residual_income?: string | null;
    stress_residual_income?: string | null;
    essential_monthly_expenses?: string | null;
    discretionary_monthly_expenses?: string | null;
    existing_monthly_obligations?: string | null;
    eligible_liquid_reserves?: string | null;
    required_minimum_liquidity_reserve?: string | null;
    max_sustainable_emi_expected?: string | null;
    max_sustainable_emi_stress?: string | null;
    proposed_emi?: string | null;
    affordability_classification?: string | null;
  };
  scenarios: Record<string, BackendScenarioDetail | null>;
  affordability?: BackendAffordabilityAssessmentResponse | null;
  explainability: {
    classification?: string | null;
    classification_explanation?: string | null;
    positive_drivers: string[];
    negative_drivers: string[];
    evidence_sufficient?: boolean | null;
    data_sufficiency?: string | null;
    confidence_label?: string | null;
  };
  methodology_summary: string;
  limitations: string[];
}

export interface BackendFlexiCreditDemoProfileSummary {
  applicant_profile_id: string;
  email: string;
  applicant_segment: string;
  gig_work_type?: string | null;
  source_count: number;
  latest_simulation_id?: string | null;
  latest_affordability_id?: string | null;
  is_synthetic_demo: boolean;
}

export interface BackendFlexiCreditReviewerRunRequest {
  proposed_emi: string | number;
  essential_monthly_expenses?: string | number | null;
  discretionary_monthly_expenses?: string | number | null;
  existing_monthly_obligations?: string | number | null;
  liquid_reserves?: string | number | null;
  liquidity_as_of_date?: string | null;
  horizon?: string;
  granularity?: string;
  seed?: number;
}

export interface BackendFlexiCreditReviewerRunResponse {
  was_newly_generated: boolean;
  simulation_run_id: string;
  affordability_assessment_id: string;
  comparison: BackendFlexiCreditComparisonResponse;
}

// --- FlexiCredit Dedicated Affordability Engine (Priority 4) ---

export type BackendAffordabilityClassification =
  | 'AFFORDABLE_ALL_SCENARIOS'
  | 'EXPECTED_AFFORDABLE_STRESS_VULNERABLE'
  | 'UNAFFORDABLE_EXPECTED'
  | 'INSUFFICIENT_EVIDENCE';

export interface BackendAffordabilityAssessmentRequest {
  application_id?: string | null;
  simulation_run_id?: string | null;
  proposed_emi: string | number;
  currency?: string;
  essential_monthly_expenses?: string | number | null;
  discretionary_monthly_expenses?: string | number | null;
  existing_monthly_obligations?: string | number | null;
  liquid_reserves?: string | number | null;
  liquidity_as_of_date?: string | null;
}

export interface BackendAffordabilityScenarioResult {
  scenario: 'OPTIMISTIC' | 'EXPECTED' | 'STRESS';
  monthly_income: string;
  essential_monthly_expenses: string;
  discretionary_monthly_expenses: string;
  existing_monthly_obligations: string;
  reserve_replenishment_deduction: string;
  residual_after_essential_and_debt: string;
  effective_residual_income: string;
  max_sustainable_emi: string;
  proposed_emi: string;
  total_debt_to_income_ratio?: string | null;
  is_affordable: boolean;
  breach_reasons: string[];
}

export interface BackendAffordabilityAssessmentResponse {
  id: string;
  applicant_profile_id: string;
  application_id?: string | null;
  simulation_run_id?: string | null;
  applicant_segment: BackendApplicantSegment;
  classification: BackendAffordabilityClassification;
  evidence_sufficient: boolean;
  policy_version: string;
  currency: string;
  proposed_emi: string;
  max_sustainable_emi_expected?: string | null;
  max_sustainable_emi_stress?: string | null;
  required_minimum_liquidity_reserve?: string | null;
  eligible_liquid_reserves?: string | null;
  scenario_breakdown?: Record<string, BackendAffordabilityScenarioResult> | null;
  explanation: string;
  limitations?: string[] | null;
  created_at: string;
}

// --- FlexiCredit Comparison Dashboard & Explainable Reports (Priority 5) ---

export interface BackendFlexiCreditComparisonResponse {
  report_contract_version: string;
  title: string;
  generated_at_utc: string;
  business_timezone: string;
  applicant_reference: string;
  applicant_segment: string;
  is_synthetic_demo: boolean;
  synthetic_label: string;
  currency: string;
  source_identifiers: {
    simulation_run_id?: string | null;
    simulation_created_at?: string | null;
    simulation_engine_version?: string | null;
    simulation_assumption_version?: string | null;
    affordability_assessment_id?: string | null;
    affordability_created_at?: string | null;
    affordability_policy_version?: string | null;
  };
  income_profile_summary: {
    recurrence_classification?: string | null;
    recurrence_rationale?: string | null;
    distinct_active_source_count?: number | null;
    verified_source_count?: number | null;
    pending_payout_amount?: string | null;
    delayed_payout_amount?: string | null;
    weekly_totals?: Array<{ week_start: string; net_settled: string; pending_amount: string }>;
    monthly_totals?: Array<{ month: string; net_settled: string; pending_amount: string }>;
    source_breakdown?: BackendIncomeSourceBreakdownItem[];
  };
  fixed_vs_variable_comparison: {
    fixed_baseline_monthly?: string | null;
    fixed_baseline_method?: string | null;
    fixed_baseline_label?: string | null;
    observed_variable_net_settled?: string | null;
    observed_weekly_mean?: string | null;
    observed_weekly_median?: string | null;
    observed_weekly_cv?: string | null;
    optimistic_monthly_income?: string | null;
    expected_monthly_income?: string | null;
    stress_monthly_income?: string | null;
    expected_residual_income?: string | null;
    stress_residual_income?: string | null;
    essential_monthly_expenses?: string | null;
    discretionary_monthly_expenses?: string | null;
    existing_monthly_obligations?: string | null;
    eligible_liquid_reserves?: string | null;
    required_minimum_liquidity_reserve?: string | null;
    max_sustainable_emi_expected?: string | null;
    max_sustainable_emi_stress?: string | null;
    proposed_emi?: string | null;
    affordability_classification?: string | null;
  };
  scenarios: Record<string, BackendScenarioDetail | null>;
  affordability?: BackendAffordabilityAssessmentResponse | null;
  explainability: {
    classification?: string | null;
    classification_explanation?: string | null;
    positive_drivers: string[];
    negative_drivers: string[];
    evidence_sufficient?: boolean | null;
    data_sufficiency?: string | null;
    confidence_label?: string | null;
  };
  methodology_summary: string;
  limitations: string[];
}

export interface BackendFlexiCreditDemoProfileSummary {
  applicant_profile_id: string;
  email: string;
  applicant_segment: string;
  gig_work_type?: string | null;
  source_count: number;
  latest_simulation_id?: string | null;
  latest_affordability_id?: string | null;
  is_synthetic_demo: boolean;
}

export interface BackendFlexiCreditReviewerRunRequest {
  proposed_emi: string | number;
  essential_monthly_expenses?: string | number | null;
  discretionary_monthly_expenses?: string | number | null;
  existing_monthly_obligations?: string | number | null;
  liquid_reserves?: string | number | null;
  liquidity_as_of_date?: string | null;
  horizon?: string;
  granularity?: string;
  seed?: number;
}

export interface BackendFlexiCreditReviewerRunResponse {
  was_newly_generated: boolean;
  simulation_run_id: string;
  affordability_assessment_id: string;
  comparison: BackendFlexiCreditComparisonResponse;
}

// --- FlexiCredit Adaptive Repayment Optimization (Priority 6) ---

export type BackendRepaymentFrequency = 'MONTHLY' | 'BIWEEKLY' | 'WEEKLY';
export type BackendFeeTreatment = 'UPFRONT' | 'FINANCED';
export type BackendFeasibilityStatus = 'FEASIBLE' | 'INFEASIBLE' | 'INSUFFICIENT_EVIDENCE';
export type BackendOptimizationOutcomeStatus =
  | 'FEASIBLE_PLANS_FOUND'
  | 'NO_FEASIBLE_PLAN'
  | 'INSUFFICIENT_EVIDENCE';

export interface BackendRepaymentOptimizationRequest {
  applicant_profile_id?: string | null;
  affordability_assessment_id?: string | null;
  simulation_run_id?: string | null;
  currency?: string;
  principals: Array<string | number>;
  annual_interest_rates_pct: Array<string | number>;
  flat_fee?: string | number;
  percentage_fee_pct?: string | number;
  fee_treatments?: BackendFeeTreatment[];
  tenures_months: number[];
  frequencies: BackendRepaymentFrequency[];
  start_dates: string[];
  preferred_tenure_months?: number | null;
  preferred_frequency?: BackendRepaymentFrequency | null;
  preferred_start_date?: string | null;
  max_acceptable_total_repayment?: string | number | null;
  max_acceptable_total_interest?: string | number | null;
  preferred_max_installment?: string | number | null;
}

export interface BackendRepaymentConstraintCheck {
  code: string;
  name: string;
  passed: boolean;
  is_missing_evidence: boolean;
  actual_value?: string | null;
  threshold_value?: string | null;
  unit: string;
  message: string;
}

export interface BackendRepaymentPlanSummary {
  id: string;
  optimization_run_id: string;
  candidate_id: string;
  feasibility_status: BackendFeasibilityStatus;
  rank_position?: number | null;
  ranking_score?: string | null;
  is_user_preferred: boolean;
  principal: string;
  annual_interest_rate_pct: string;
  effective_annual_rate_pct: string;
  flat_fee: string;
  percentage_fee_pct: string;
  fee_treatment: BackendFeeTreatment;
  total_fees: string;
  tenure_months: number;
  tenure_periods: number;
  repayment_frequency: BackendRepaymentFrequency;
  start_date: string;
  periodic_installment: string;
  monthly_equivalent_installment: string;
  total_interest: string;
  total_repayment: string;
  expected_installment_to_income?: string | null;
  stress_installment_to_income?: string | null;
  expected_total_dti?: string | null;
  stress_total_dti?: string | null;
  expected_headroom?: string | null;
  stress_headroom?: string | null;
  liquidity_reserve_headroom?: string | null;
  constraints_snapshot: BackendRepaymentConstraintCheck[];
  ranking_breakdown?: Record<string, string> | null;
  explanation: string;
}

export interface BackendRepaymentScheduleEntry {
  installment_number: number;
  repayment_date: string;
  opening_principal: string;
  accrued_interest: string;
  fees_due: string;
  installment_amount: string;
  principal_repaid: string;
  interest_paid: string;
  closing_principal: string;
}

export interface BackendRepaymentPlanDetail extends BackendRepaymentPlanSummary {
  schedule_entries: BackendRepaymentScheduleEntry[];
}

export interface BackendRepaymentOptimizationResponse {
  id: string;
  applicant_profile_id: string;
  application_id?: string | null;
  affordability_assessment_id: string;
  simulation_run_id?: string | null;
  applicant_segment: string;
  outcome_status: BackendOptimizationOutcomeStatus;
  policy_version: string;
  ranking_policy_version: string;
  currency: string;
  total_candidates: number;
  feasible_count: number;
  infeasible_count: number;
  insufficient_evidence_count: number;
  search_space_snapshot: Record<string, unknown>;
  policy_snapshot: Record<string, unknown>;
  summary: string;
  created_at: string;
  plans: BackendRepaymentPlanSummary[];
}

// --- FlexiCredit Early-Warning & Financial Stress Monitoring (Priority 7) ---

export type BackendSignalCode =
  | 'PAYOUT_DECLINE'
  | 'INCOME_GAP'
  | 'REDUCED_WORK_ACTIVITY'
  | 'ESSENTIAL_EXPENSE_INCREASE'
  | 'OBLIGATION_INCREASE'
  | 'LIQUIDITY_BUFFER_DECLINE'
  | 'REPEATED_SCENARIO_SHORTFALL';

export type BackendWarningSeverity = 'INFO' | 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
export type BackendWarningStatus = 'ACTIVE' | 'ACKNOWLEDGED' | 'RESOLVED' | 'SUPERSEDED' | 'EXPIRED';

export interface BackendMonitoringEvaluationResponse {
  id: string;
  applicant_profile_id: string;
  applicant_segment: string;
  monitoring_policy_version: string;
  severity_policy_version: string;
  deduplication_policy_version: string;
  currency: string;
  as_of_date: string;
  execution_status: string;
  triggered_count: number;
  normal_count: number;
  insufficient_evidence_count: number;
  signals_snapshot: Array<{
    signal_code: BackendSignalCode;
    status: 'TRIGGERED' | 'NORMAL' | 'INSUFFICIENT_EVIDENCE';
    severity: BackendWarningSeverity;
    observed_value?: string | null;
    baseline_value?: string | null;
    threshold_value?: string | null;
    percentage_change?: string | null;
    unit: string;
    window_start: string;
    window_end: string;
    source_context: string;
    source_identifiers: string[];
    evidence_fresh: boolean;
    explanation: string;
  }>;
  summary: string;
  created_at: string;
}

export interface BackendFinancialWarningResponse {
  id: string;
  applicant_profile_id: string;
  latest_evaluation_id?: string | null;
  applicant_segment: string;
  signal_code: BackendSignalCode;
  severity: BackendWarningSeverity;
  status: BackendWarningStatus;
  deduplication_key: string;
  source_context: string;
  observed_value?: string | null;
  baseline_value?: string | null;
  threshold_value?: string | null;
  percentage_change?: string | null;
  unit: string;
  window_start: string;
  window_end: string;
  evidence_fresh: boolean;
  monitoring_policy_version: string;
  source_identifiers: string[];
  explanation: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  resolution_note?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendFinancialWarningEventResponse {
  id: string;
  warning_id: string;
  event_type: string;
  previous_severity?: BackendWarningSeverity | null;
  new_severity: BackendWarningSeverity;
  previous_status?: BackendWarningStatus | null;
  new_status: BackendWarningStatus;
  evidence_fingerprint: string;
  note: string;
  created_at: string;
}

export interface BackendMonitoringSummaryResponse {
  applicant_profile_id: string;
  applicant_segment: string;
  last_evaluated_at?: string | null;
  is_monitoring_fresh: boolean;
  active_warning_count: number;
  acknowledged_warning_count: number;
  resolved_warning_count: number;
  unread_notification_count: number;
  highest_active_severity?: BackendWarningSeverity | null;
  insufficient_evidence_signals: number;
  informational_disclaimer: string;
}

// --- FlexiCredit Multilingual Explanations & Worker Fairness (Priority 8) ---

export type BackendSupportedLocale = 'en' | 'hi';

export type BackendExplanationDomain =
  | 'STUDENT_ASSESSMENT'
  | 'GIG_WORKER_ASSESSMENT'
  | 'INCOME_AGGREGATION'
  | 'SCENARIO_SIMULATION'
  | 'AFFORDABILITY'
  | 'REPAYMENT_OPTIMIZATION'
  | 'FINANCIAL_MONITORING';

export interface BackendLocalizedExplanationResponse {
  explanation_code: string;
  domain: BackendExplanationDomain;
  locale: string;
  catalog_version: string;
  contract_version: string;
  terminology_version: string;
  source_entity_type: string;
  source_entity_id: string;
  calculation_policy_version: string;
  classification_code: string;
  template_id: string;
  parameters: Record<string, unknown>;
  rendered_title: string;
  rendered_summary: string;
  rendered_details: string[];
  limitations: string[];
  fallback_used: boolean;
  fallback_reason?: string | null;
  generated_at: string;
}

export interface BackendFairnessMetricRate {
  numerator: number;
  denominator: number;
  rate?: number | null;
  ci_lower?: number | null;
  ci_upper?: number | null;
  is_small_sample: boolean;
  unit: string;
}

export interface BackendFairnessCohortRow {
  worker_category: string;
  sample_count: number;
  eligible_count: number;
  insufficient_evidence_count: number;
  is_small_sample: boolean;
  small_sample_note?: string | null;
  provenance_breakdown: string[];
  policy_versions_observed: string[];
  metrics: {
    insufficient_evidence_rate: BackendFairnessMetricRate;
    evidence_freshness_rate: BackendFairnessMetricRate;
    simulation_coverage_rate: BackendFairnessMetricRate;
    repayment_coverage_rate: BackendFairnessMetricRate;
    stress_affordable_rate_among_eligible: BackendFairnessMetricRate;
    stress_vulnerable_rate_among_eligible: BackendFairnessMetricRate;
    unaffordable_expected_rate_among_eligible: BackendFairnessMetricRate;
    no_feasible_plan_rate: BackendFairnessMetricRate;
    max_sustainable_emi_stress_ci: {
      sample_count: number;
      mean?: number | null;
      ci_lower?: number | null;
      ci_upper?: number | null;
      is_small_sample: boolean;
    };
    stress_headroom_ci: {
      sample_count: number;
      mean?: number | null;
      ci_lower?: number | null;
      ci_upper?: number | null;
      is_small_sample: boolean;
    };
    mean_repayment_feasible_rate?: number | null;
  };
}

export interface BackendFairnessEvaluationResponse {
  id: string;
  dataset_origin: 'REAL_PRODUCTION' | 'SYNTHETIC_BENCHMARK';
  fairness_evaluation_version: string;
  cohort_definition_version: string;
  metric_contract_version: string;
  min_sample_size: number;
  total_samples: number;
  cohorts_payload: BackendFairnessCohortRow[];
  limitations: string[];
  governance_disclaimer: string;
  created_at: string;
}

export interface BackendWarningNotificationResponse {
  id: string;
  warning_id: string;
  applicant_profile_id: string;
  channel: string;
  event_type: string;
  title: string;
  preview_message: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface BackendExplanationLocalesResponse {
  supported_locales?: string[];
  locales?: Array<{ code: string; label?: string; native_label?: string }>;
  default_locale?: string;
}
