// @parakh/api
// Authoritative API Client and Contract Adapters for PARAKH Platform
// Single communication layer between Next.js frontend and FastAPI backend

import type {
  CreditAssessmentResult,
  DocumentRequest,
  DocumentReviewInput,
  LoginRequest,
  TokenResponse,
  UserResponse,
  UserCreateRequest,
  OperationalAlert,
  AuditLogEntry,
} from '@parakh/types';

import { ApiError, type ApiErrorCode } from './errors';
import type {
  BackendApplicantProfile,
  BackendApplicantProfileCreate,
  BackendApplicantProfileUpdate,
  BackendApplication,
  BackendApplicationCreate,
  BackendApplicationUpdate,
  BackendAssessment,
  BackendFinancialSignal,
  BackendFinancialSignalCreate,
  BackendConsent,
  BackendConsentCreate,
  BackendConsentPreferences,
  BackendConsentPreferencesUpdate,
  BackendConsentPreferenceItem,
  BackendUnderwriterReview,
  BackendUnderwriterReviewCreate,
  BackendModelVersion,
  BackendFairnessAuditRequest,
  BackendFairnessAuditResponse,
  BackendGlobalSHAPResponse,
  BackendAuditLog,
  BackendPortfolioAnalytics,
  BackendSectorRiskItem,
  BackendDocumentRequest,
  BackendDocumentRequestCreate,
  BackendDocumentRequestResponse,
  BackendDocumentSubmissionResponse,
  BackendSubmittedDocumentResponse,
  BackendDocumentReviewRequest,
  BackendOperationalAlertResponse,
  PortfolioAnalyticsQueryParams,
} from './types';
import {
  adaptAssessment,
  adaptDocumentRequest,
  adaptPortfolioAnalytics,
  adaptSectorRisk,
  adaptOperationalAlert,
  adaptAuditLog,
  type AdaptedPortfolioAnalytics,
  type AdaptedSectorRisk,
} from './adapters';

export * from './errors';
export * from './types';
export * from './adapters';
export type { AuditLogEntry } from '@parakh/types';

export interface ApiClientConfig {
  baseUrl?: string;
  timeoutMs?: number;
  headers?: Record<string, string>;
  token?: string | null;
  onUnauthorized?: () => void;
}

export interface ApiRequestOptions extends RequestInit {
  maxRetries?: number;
}

export class ParakhApiClient {
  private baseUrl: string;
  private timeoutMs: number;
  private defaultHeaders: Record<string, string>;
  private token: string | null = null;
  private onUnauthorized?: () => void;

  constructor(config?: ApiClientConfig) {
    const envUrl =
      typeof process !== 'undefined' && process.env
        ? typeof window === 'undefined'
          ? process.env.INTERNAL_API_URL || process.env.NEXT_PUBLIC_API_URL
          : process.env.NEXT_PUBLIC_API_URL
        : undefined;
    this.baseUrl = config?.baseUrl || envUrl || 'http://localhost:8000';
    this.timeoutMs = config?.timeoutMs || 15000;
    this.token = config?.token || null;
    this.onUnauthorized = config?.onUnauthorized;
    this.defaultHeaders = {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(config?.headers || {}),
    };
  }

  setToken(token: string | null): void {
    this.token = token;
  }

  getToken(): string | null {
    return this.token;
  }

  clearToken(): void {
    this.token = null;
  }

  setOnUnauthorized(handler?: () => void): void {
    this.onUnauthorized = handler;
  }

  public async request<T>(endpoint: string, options?: ApiRequestOptions): Promise<T> {
    const method = (options?.method || 'GET').toUpperCase();
    const isIdempotent = method === 'GET' || method === 'HEAD';
    // Allow at most 1 retry for idempotent operations on transient failures (status 0, 408, 502..504)
    // Non-idempotent operations (POST, PUT, PATCH, DELETE) are NEVER retried automatically
    const maxRetries = isIdempotent ? (options?.maxRetries ?? 1) : 0;

    let attempt = 0;
    while (true) {
      try {
        return await this.executeRequest<T>(endpoint, options);
      } catch (err: unknown) {
        if (err instanceof ApiError) {
          const isTransient =
            err.status === 0 ||
            err.status === 408 ||
            (err.status >= 502 && err.status <= 504);
          if (isIdempotent && isTransient && attempt < maxRetries) {
            attempt++;
            await new Promise((resolve) => setTimeout(resolve, 150 * attempt));
            continue;
          }
        }
        throw err;
      }
    }
  }

  private async executeRequest<T>(endpoint: string, options?: ApiRequestOptions): Promise<T> {
    const url = `${this.baseUrl.replace(/\/$/, '')}/${endpoint.replace(/^\//, '')}`;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);

    const headers: Record<string, string> = {
      ...this.defaultHeaders,
      ...((options?.headers as Record<string, string>) || {}),
    };

    // If body is FormData, let the runtime set multipart boundary automatically
    if (typeof FormData !== 'undefined' && options?.body instanceof FormData) {
      delete headers['Content-Type'];
    }

    if (this.token && !headers['Authorization']) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers,
      });

      if (!response.ok) {
        if (response.status === 401 && this.onUnauthorized) {
          this.onUnauthorized();
        }

        let errorData: unknown;
        try {
          errorData = await response.json();
        } catch {
          try {
            errorData = await response.text();
          } catch {
            errorData = null;
          }
        }
        throw ApiError.fromResponse(response.status, errorData);
      }

      // Handle 204 No Content
      if (response.status === 204) {
        return undefined as unknown as T;
      }

      try {
        return (await response.json()) as T;
      } catch (parseErr: unknown) {
        throw new ApiError(
          'Failed to parse server response as JSON',
          502,
          parseErr,
          'SCHEMA_ERROR',
          'The server returned an invalid or malformed response.'
        );
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) throw err;
      if (err instanceof Error && err.name === 'AbortError') {
        throw new ApiError(
          'Request timed out',
          408,
          null,
          'TIMEOUT',
          'The request timed out waiting for the server to respond.'
        );
      }
      throw new ApiError(
        err instanceof Error ? err.message : 'Network connection error occurred',
        0,
        err,
        'NETWORK_ERROR',
        'Unable to reach the server. Please check your network connection.'
      );
    } finally {
      clearTimeout(timer);
    }
  }

  // =========================================================================
  // 1. AUTHENTICATION & IDENTITY ENDPOINTS
  // =========================================================================

  async login(credentials: LoginRequest): Promise<TokenResponse> {
    const response = await this.request<TokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({
        email: credentials.email.trim().toLowerCase(),
        password: credentials.password,
      }),
    });
    if (response.access_token) {
      this.setToken(response.access_token);
    }
    return response;
  }

  async getMe(): Promise<UserResponse> {
    return this.request<UserResponse>('/api/v1/auth/me', {
      method: 'GET',
    });
  }

  async register(data: UserCreateRequest): Promise<UserResponse> {
    return this.request<UserResponse>('/api/v1/users', {
      method: 'POST',
      body: JSON.stringify({
        email: data.email.trim().toLowerCase(),
        password: data.password,
        role: data.role || 'APPLICANT',
      }),
    });
  }

  // =========================================================================
  // 2. APPLICANT PROFILES
  // =========================================================================

  async createApplicant(data: BackendApplicantProfileCreate): Promise<BackendApplicantProfile> {
    const payload = {
      ...data,
      gig_work_type: data.gig_work_type || data.work_type || 'GIG_WORKER',
      years_working:
        data.years_working !== undefined
          ? data.years_working
          : data.experience_months
          ? Number((data.experience_months / 12).toFixed(1))
          : undefined,
      business_or_loan_purpose:
        data.business_or_loan_purpose || data.preferred_loan_purpose,
      average_working_days:
        data.average_working_days !== undefined
          ? data.average_working_days
          : data.average_working_days_per_week
          ? Math.min(31, Math.round(data.average_working_days_per_week * 4.33))
          : undefined,
    };
    return this.request<BackendApplicantProfile>('/api/v1/applicants', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getApplicantProfile(profileId: string): Promise<BackendApplicantProfile> {
    return this.request<BackendApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}`, {
      method: 'GET',
    });
  }

  async getApplicantByUserId(userId: string): Promise<BackendApplicantProfile> {
    return this.request<BackendApplicantProfile>(`/api/v1/applicants/user/${encodeURIComponent(userId)}`, {
      method: 'GET',
    });
  }

  async updateApplicantProfile(
    profileId: string,
    data: BackendApplicantProfileUpdate | Partial<BackendApplicantProfileCreate>
  ): Promise<BackendApplicantProfile> {
    return this.request<BackendApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  // =========================================================================
  // 3. CREDIT APPLICATIONS
  // =========================================================================

  async getApplications(params?: {
    skip?: number;
    limit?: number;
    status?: string;
    applicant_profile_id?: string;
  }): Promise<BackendApplication[]> {
    const query = new URLSearchParams();
    if (params?.skip !== undefined) query.append('skip', String(params.skip));
    if (params?.limit !== undefined) query.append('limit', String(params.limit));
    if (params?.status) query.append('status', params.status);
    if (params?.applicant_profile_id) query.append('applicant_profile_id', params.applicant_profile_id);
    const qs = query.toString();
    return this.request<BackendApplication[]>(`/api/v1/applications${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
  }

  async createApplication(data: BackendApplicationCreate): Promise<BackendApplication> {
    return this.request<BackendApplication>('/api/v1/applications', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getApplicationById(applicationId: string): Promise<BackendApplication> {
    return this.request<BackendApplication>(`/api/v1/applications/${encodeURIComponent(applicationId)}`, {
      method: 'GET',
    });
  }

  async getApplicationsByApplicant(applicantProfileId: string): Promise<BackendApplication[]> {
    return this.request<BackendApplication[]>(
      `/api/v1/applications/applicant/${encodeURIComponent(applicantProfileId)}`,
      { method: 'GET' }
    );
  }

  async updateApplicationStatus(
    applicationId: string,
    status: string,
    _note?: string
  ): Promise<BackendApplication> {
    return this.request<BackendApplication>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/status`,
      {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }
    );
  }

  /**
   * P3-06: Update application loan terms (requested_loan_amount, loan_purpose, preferred_repayment_period)
   * Dispatches PATCH /api/v1/applications/{application_id}.
   */
  async updateApplication(
    applicationId: string,
    data: BackendApplicationUpdate
  ): Promise<BackendApplication> {
    return this.request<BackendApplication>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(data),
      }
    );
  }

  // =========================================================================
  // 4. CREDIT ASSESSMENTS
  // =========================================================================

  async triggerAssessment(applicationId: string, modelVersionId?: string): Promise<BackendAssessment> {
    const qs = modelVersionId ? `?model_version_id=${encodeURIComponent(modelVersionId)}` : '';
    const res = await this.request<BackendAssessment>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/assess${qs}`,
      {
        method: 'POST',
      }
    );
    if (typeof window !== 'undefined' && window.sessionStorage) {
      try {
        window.sessionStorage.setItem(`parakh_assessment_${applicationId}`, JSON.stringify(res));
      } catch {}
    }
    return res;
  }

  async getAssessmentById(assessmentId: string): Promise<BackendAssessment> {
    return this.request<BackendAssessment>(`/api/v1/assessments/${encodeURIComponent(assessmentId)}`, {
      method: 'GET',
    });
  }

  async getLatestAssessmentByApplication(applicationId: string): Promise<BackendAssessment> {
    return this.request<BackendAssessment>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/assessments/latest`,
      { method: 'GET' }
    );
  }

  /**
   * P2-11: Fetch all historical assessments for an application in reverse-chronological order.
   * Required by the reviewer/admin application dossier historical assessment section.
   * Authorization follows existing application ownership/role rules enforced by the backend.
   */
  async getAssessmentsByApplication(applicationId: string): Promise<BackendAssessment[]> {
    return this.request<BackendAssessment[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/assessments`,
      { method: 'GET' }
    );
  }

  // =========================================================================
  // 5. FINANCIAL SIGNALS
  // =========================================================================

  async recordFinancialSignals(
    applicationId: string,
    signals: BackendFinancialSignalCreate
  ): Promise<BackendFinancialSignal> {
    return this.request<BackendFinancialSignal>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/financial-signals`,
      {
        method: 'POST',
        body: JSON.stringify(signals),
      }
    );
  }

  async getFinancialSignals(applicationId: string): Promise<BackendFinancialSignal[]> {
    return this.request<BackendFinancialSignal[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/financial-signals`,
      { method: 'GET' }
    );
  }

  // =========================================================================
  // 6. CONSENTS
  // =========================================================================

  async createConsent(data: BackendConsentCreate): Promise<BackendConsent> {
    return this.request<BackendConsent>('/api/v1/consents', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getActiveConsentsByApplication(applicationId: string): Promise<BackendConsent[]> {
    return this.request<BackendConsent[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/consents/active`,
      { method: 'GET' }
    );
  }

  async revokeConsent(consentId: string): Promise<BackendConsent> {
    return this.request<BackendConsent>(`/api/v1/consents/${encodeURIComponent(consentId)}/revoke`, {
      method: 'POST',
    });
  }

  async getConsentPreferences(userId?: string): Promise<BackendConsentPreferences> {
    const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
    return this.request<BackendConsentPreferences>(`/api/v1/consents/preferences${query}`, {
      method: 'GET',
    });
  }

  async updateConsentPreferences(
    preferences: BackendConsentPreferencesUpdate,
    userId?: string
  ): Promise<BackendConsentPreferences> {
    const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
    return this.request<BackendConsentPreferences>(`/api/v1/consents/preferences${query}`, {
      method: 'PATCH',
      body: JSON.stringify(preferences),
    });
  }

  async revokeConsentPreference(
    preferenceKey: string,
    userId?: string
  ): Promise<BackendConsentPreferences> {
    const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
    return this.request<BackendConsentPreferences>(
      `/api/v1/consents/preferences/${encodeURIComponent(preferenceKey)}/revoke${query}`,
      { method: 'POST' }
    );
  }

  // =========================================================================
  // 7. UNDERWRITER REVIEWS
  // =========================================================================

  async createReview(
    applicationId: string,
    review: BackendUnderwriterReviewCreate
  ): Promise<BackendUnderwriterReview> {
    const payload = {
      application_id: applicationId,
      ...review,
    };
    return this.request<BackendUnderwriterReview>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/reviews`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async getReviewsByApplication(applicationId: string): Promise<BackendUnderwriterReview[]> {
    return this.request<BackendUnderwriterReview[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/reviews`,
      { method: 'GET' }
    );
  }

  async getReviewsByReviewer(reviewerId: string): Promise<BackendUnderwriterReview[]> {
    return this.request<BackendUnderwriterReview[]>(
      `/api/v1/reviewers/${encodeURIComponent(reviewerId)}/reviews`,
      { method: 'GET' }
    );
  }

  // =========================================================================
  // DOCUMENT REQUESTS (Phase 1 Foundation)
  // =========================================================================

  async createDocumentRequest(
    applicationId: string,
    data: BackendDocumentRequestCreate
  ): Promise<BackendDocumentRequestResponse> {
    const payload = {
      application_id: applicationId,
      ...data,
    };
    return this.request<BackendDocumentRequestResponse>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async getDocumentRequests(applicationId: string): Promise<BackendDocumentRequestResponse[]> {
    return this.request<BackendDocumentRequestResponse[]>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests`,
      { method: 'GET' }
    );
  }

  async submitDocumentRequest(
    applicationId: string,
    requestId: string,
    file: File | Blob,
    filename?: string
  ): Promise<BackendDocumentSubmissionResponse> {
    const formData = new FormData();
    if (typeof File !== 'undefined' && file instanceof File) {
      formData.append('file', file);
    } else {
      formData.append('file', file, filename || 'document');
    }

    return this.request<BackendDocumentSubmissionResponse>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests/${encodeURIComponent(requestId)}/submission`,
      {
        method: 'POST',
        body: formData,
      }
    );
  }

  async getSubmittedDocument(
    applicationId: string,
    requestId: string
  ): Promise<BackendSubmittedDocumentResponse> {
    return this.request<BackendSubmittedDocumentResponse>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests/${encodeURIComponent(
        requestId
      )}/submission`,
      { method: 'GET' }
    );
  }

  async downloadSubmittedDocumentFile(
    applicationId: string,
    requestId: string,
    download = false
  ): Promise<{ blob: Blob; filename: string }> {
    const qs = download ? '?download=true' : '';
    const url = `${this.baseUrl.replace(/\/$/, '')}/api/v1/applications/${encodeURIComponent(
      applicationId
    )}/document-requests/${encodeURIComponent(requestId)}/submission/file${qs}`;
    const headers: Record<string, string> = {};
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.timeoutMs);
    let response: Response;
    try {
      response = await fetch(url, { headers, signal: controller.signal });
    } catch (err: unknown) {
      if ((err as { name?: string })?.name === 'AbortError') {
        throw new ApiError('Document download request timed out.', 408, null, 'TIMEOUT');
      }
      throw new ApiError('Network error while downloading document.', 0, null, 'NETWORK_ERROR');
    } finally {
      clearTimeout(timeoutId);
    }
    if (!response.ok) {
      if (response.status === 401 && this.onUnauthorized) {
        this.onUnauthorized();
      }
      let errData = null;
      try {
        errData = await response.json();
      } catch {}
      throw ApiError.fromResponse(response.status, errData);
    }
    const disposition = response.headers.get('Content-Disposition') || '';
    let filename = 'document';
    const match = disposition.match(/filename=["']?([^"';]+)["']?/i);
    if (match && match[1]) {
      filename = match[1];
    }
    const blob = await response.blob();
    return { blob, filename };
  }

  async reviewDocumentRequest(
    applicationId: string,
    requestId: string,
    review: BackendDocumentReviewRequest
  ): Promise<BackendDocumentRequestResponse> {
    return this.request<BackendDocumentRequestResponse>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests/${encodeURIComponent(
        requestId
      )}/review`,
      {
        method: 'POST',
        body: JSON.stringify(review),
      }
    );
  }

  async reviewDocumentRequestAdapted(
    applicationId: string,
    requestId: string,
    review: DocumentReviewInput
  ): Promise<DocumentRequest> {
    const raw = await this.reviewDocumentRequest(applicationId, requestId, {
      decision: review.decision,
      notes: review.notes,
    });
    return adaptDocumentRequest(raw);
  }

  async getDocumentRequestsAdapted(applicationId: string): Promise<DocumentRequest[]> {
    const rawList = await this.getDocumentRequests(applicationId);
    return rawList.map((r) => adaptDocumentRequest(r));
  }

  async requestDocumentReplacement(
    applicationId: string,
    requestId: string,
    notes?: string
  ): Promise<BackendDocumentRequestResponse> {
    return this.request<BackendDocumentRequestResponse>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests/${encodeURIComponent(
        requestId
      )}/replacement`,
      {
        method: 'POST',
        body: JSON.stringify({ notes }),
      }
    );
  }

  async requestDocumentReplacementAdapted(
    applicationId: string,
    requestId: string,
    notes?: string
  ): Promise<DocumentRequest> {
    const raw = await this.requestDocumentReplacement(applicationId, requestId, notes);
    return adaptDocumentRequest(raw);
  }

  async checkPendingDocumentRequests(applicationId: string): Promise<boolean> {
    const res = await this.request<{ has_pending: boolean }>(
      `/api/v1/applications/${encodeURIComponent(applicationId)}/document-requests/pending-check`,
      { method: 'GET' }
    );
    return res.has_pending;
  }


  // =========================================================================
  // 8. MODEL VERSIONS
  // =========================================================================

  async getModelVersions(params?: {
    skip?: number;
    limit?: number;
    is_active?: boolean;
  }): Promise<BackendModelVersion[]> {
    const query = new URLSearchParams();
    if (params?.skip !== undefined) query.append('skip', String(params.skip));
    if (params?.limit !== undefined) query.append('limit', String(params.limit));
    if (params?.is_active !== undefined) query.append('is_active', String(params.is_active));
    const qs = query.toString();
    return this.request<BackendModelVersion[]>(`/api/v1/model-versions${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
  }

  async activateModelVersion(id: string): Promise<BackendModelVersion> {
    return this.request<BackendModelVersion>(
      `/api/v1/model-versions/${encodeURIComponent(id)}/activate`,
      { method: 'POST' }
    );
  }

  async runFairnessAudit(
    id: string,
    data?: BackendFairnessAuditRequest
  ): Promise<BackendFairnessAuditResponse> {
    return this.request<BackendFairnessAuditResponse>(
      `/api/v1/model-versions/${encodeURIComponent(id)}/fairness-audit`,
      {
        method: 'POST',
        body: JSON.stringify(data || {}),
      }
    );
  }

  /**
   * P2-10: Compute global/model-level SHAP feature importance for a registered model version.
   * Uses the existing TreeSHAP infrastructure over the offline evaluation dataset.
   * Results represent model-level feature importance — NOT individual applicant explanations.
   * Restricted to ADMIN and REVIEWER roles by the backend.
   */
  async getGlobalSHAP(modelVersionId: string): Promise<BackendGlobalSHAPResponse> {
    return this.request<BackendGlobalSHAPResponse>(
      `/api/v1/model-versions/${encodeURIComponent(modelVersionId)}/global-shap`,
      { method: 'POST' }
    );
  }

  // =========================================================================
  // 9. AUDIT LOGS
  // =========================================================================

  async getAuditLogs(params?: {
    skip?: number;
    limit?: number;
    action?: string;
    entity_type?: string;
    entity_id?: string;
    user_id?: string;
    application_id?: string;
  }): Promise<BackendAuditLog[]> {
    const query = new URLSearchParams();
    if (params?.skip !== undefined) query.append('skip', String(params.skip));
    if (params?.limit !== undefined) query.append('limit', String(params.limit));
    if (params?.action) query.append('action', params.action);
    if (params?.entity_type) query.append('entity_type', params.entity_type);
    if (params?.entity_id) query.append('entity_id', params.entity_id);
    if (params?.user_id) query.append('user_id', params.user_id);
    if (params?.application_id) query.append('application_id', params.application_id);
    const qs = query.toString();
    return this.request<BackendAuditLog[]>(`/api/v1/audit-logs${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
  }

  async getAuditLogsAdapted(params?: {
    skip?: number;
    limit?: number;
    action?: string;
    entity_type?: string;
    entity_id?: string;
    user_id?: string;
    application_id?: string;
  }): Promise<AuditLogEntry[]> {
    const raw = await this.getAuditLogs(params);
    return raw.map(adaptAuditLog);
  }

  // =========================================================================
  // 10. PORTFOLIO ANALYTICS
  // =========================================================================

  async getPortfolioAnalytics(params?: PortfolioAnalyticsQueryParams): Promise<BackendPortfolioAnalytics> {
    const query = new URLSearchParams();
    if (params?.start_date) query.append('start_date', params.start_date);
    if (params?.end_date) query.append('end_date', params.end_date);
    const qs = query.toString();
    return this.request<BackendPortfolioAnalytics>(`/api/v1/analytics/portfolio${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
  }

  async getSectorRisk(): Promise<BackendSectorRiskItem[]> {
    return this.request<BackendSectorRiskItem[]>('/api/v1/analytics/sector-risk', {
      method: 'GET',
    });
  }

  async getPortfolioAnalyticsAdapted(params?: PortfolioAnalyticsQueryParams): Promise<AdaptedPortfolioAnalytics> {
    const raw = await this.getPortfolioAnalytics(params);
    return adaptPortfolioAnalytics(raw);
  }

  async getSectorRiskAdapted(): Promise<AdaptedSectorRisk[]> {
    const raw = await this.getSectorRisk();
    return adaptSectorRisk(raw);
  }

  // =========================================================================
  // 11. ADAPTER-BACKED CONVENIENCE METHODS (Frontend Domain Models)
  // =========================================================================

  async triggerAssessmentAdapted(
    applicationId: string,
    modelVersionId?: string
  ): Promise<CreditAssessmentResult> {
    const raw = await this.triggerAssessment(applicationId, modelVersionId);
    return adaptAssessment(raw);
  }

  // --- Operational Alerts ---

  async getOperationalAlerts(params?: {
    status?: string;
    limit?: number;
    skip?: number;
  }): Promise<OperationalAlert[]> {
    const query = new URLSearchParams();
    if (params?.status) query.set('status', params.status);
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.skip) query.set('skip', String(params.skip));
    const qs = query.toString();
    const endpoint = `/api/v1/operational-alerts${qs ? `?${qs}` : ''}`;
    const data = await this.request<BackendOperationalAlertResponse[]>(endpoint, {
      method: 'GET',
    });
    return (data || []).map(adaptOperationalAlert);
  }

  async getOperationalAlert(id: string): Promise<OperationalAlert> {
    const data = await this.request<BackendOperationalAlertResponse>(
      `/api/v1/operational-alerts/${encodeURIComponent(id)}`,
      { method: 'GET' }
    );
    return adaptOperationalAlert(data);
  }

  async acknowledgeOperationalAlert(id: string): Promise<OperationalAlert> {
    const data = await this.request<BackendOperationalAlertResponse>(
      `/api/v1/operational-alerts/${encodeURIComponent(id)}/acknowledge`,
      { method: 'PATCH' }
    );
    return adaptOperationalAlert(data);
  }

  async resolveOperationalAlert(id: string): Promise<OperationalAlert> {
    const data = await this.request<BackendOperationalAlertResponse>(
      `/api/v1/operational-alerts/${encodeURIComponent(id)}/resolve`,
      { method: 'PATCH' }
    );
    return adaptOperationalAlert(data);
  }

  // =========================================================================
  // 12. STUDENT PROFILE, FINANCIAL RECORDS & DOSSIER
  // =========================================================================

  async getMyStudentProfile(): Promise<import('./types').BackendStudentProfileResponse | null> {
    try {
      return await this.request<import('./types').BackendStudentProfileResponse>(
        '/api/v1/students/profile/me',
        { method: 'GET' }
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    }
  }

  async createStudentProfile(
    payload: import('./types').BackendStudentProfileCreate
  ): Promise<import('./types').BackendStudentProfileResponse> {
    return this.request('/api/v1/students/profile', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async updateStudentProfile(
    studentProfileId: string,
    payload: Partial<import('./types').BackendStudentProfileCreate>
  ): Promise<import('./types').BackendStudentProfileResponse> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async getStudentFinancialSummary(
    studentProfileId: string
  ): Promise<import('./types').BackendStudentFinancialSummary> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/summary`, {
      method: 'GET',
    });
  }

  async getStudentDossier(
    applicantProfileId: string
  ): Promise<import('./types').BackendStudentDossierResponse> {
    return this.request(`/api/v1/students/dossier/${encodeURIComponent(applicantProfileId)}`, {
      method: 'GET',
    });
  }

  async listStudentFunding(
    studentProfileId: string
  ): Promise<import('./types').BackendStudentFundingRecordResponse[]> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/funding`, {
      method: 'GET',
    });
  }

  async createStudentFunding(
    studentProfileId: string,
    payload: import('./types').BackendStudentFundingRecordCreate
  ): Promise<import('./types').BackendStudentFundingRecordResponse> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/funding`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async deleteStudentFunding(recordId: string): Promise<void> {
    await this.request(`/api/v1/students/funding/${encodeURIComponent(recordId)}`, {
      method: 'DELETE',
    });
  }

  async updateStudentFunding(
    recordId: string,
    payload: Partial<import('./types').BackendStudentFundingRecordCreate>
  ): Promise<import('./types').BackendStudentFundingRecordResponse> {
    return this.request(`/api/v1/students/funding/${encodeURIComponent(recordId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async verifyStudentFunding(
    recordId: string,
    verificationStatus: import('./types').BackendVerificationStatus,
    reviewerNotes?: string
  ): Promise<import('./types').BackendStudentFundingRecordResponse> {
    return this.request(`/api/v1/students/funding/${encodeURIComponent(recordId)}/verify`, {
      method: 'PATCH',
      body: JSON.stringify({
        verification_status: verificationStatus,
        reviewer_notes: reviewerNotes,
      }),
    });
  }

  async listStudentExpenses(
    studentProfileId: string
  ): Promise<import('./types').BackendStudentExpenseRecordResponse[]> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/expenses`, {
      method: 'GET',
    });
  }

  async createStudentExpense(
    studentProfileId: string,
    payload: import('./types').BackendStudentExpenseRecordCreate
  ): Promise<import('./types').BackendStudentExpenseRecordResponse> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/expenses`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async deleteStudentExpense(recordId: string): Promise<void> {
    await this.request(`/api/v1/students/expenses/${encodeURIComponent(recordId)}`, {
      method: 'DELETE',
    });
  }

  async updateStudentExpense(
    recordId: string,
    payload: Partial<import('./types').BackendStudentExpenseRecordCreate>
  ): Promise<import('./types').BackendStudentExpenseRecordResponse> {
    return this.request(`/api/v1/students/expenses/${encodeURIComponent(recordId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async verifyStudentExpense(
    recordId: string,
    verificationStatus: import('./types').BackendVerificationStatus,
    reviewerNotes?: string
  ): Promise<import('./types').BackendStudentExpenseRecordResponse> {
    return this.request(`/api/v1/students/expenses/${encodeURIComponent(recordId)}/verify`, {
      method: 'PATCH',
      body: JSON.stringify({
        verification_status: verificationStatus,
        reviewer_notes: reviewerNotes,
      }),
    });
  }

  async listStudentLiquidity(
    studentProfileId: string
  ): Promise<import('./types').BackendStudentLiquidityRecordResponse[]> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/liquidity`, {
      method: 'GET',
    });
  }

  async createStudentLiquidity(
    studentProfileId: string,
    payload: import('./types').BackendStudentLiquidityRecordCreate
  ): Promise<import('./types').BackendStudentLiquidityRecordResponse> {
    return this.request(`/api/v1/students/profile/${encodeURIComponent(studentProfileId)}/liquidity`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async deleteStudentLiquidity(recordId: string): Promise<void> {
    await this.request(`/api/v1/students/liquidity/${encodeURIComponent(recordId)}`, {
      method: 'DELETE',
    });
  }

  async updateStudentLiquidity(
    recordId: string,
    payload: Partial<import('./types').BackendStudentLiquidityRecordCreate>
  ): Promise<import('./types').BackendStudentLiquidityRecordResponse> {
    return this.request(`/api/v1/students/liquidity/${encodeURIComponent(recordId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async verifyStudentLiquidity(
    recordId: string,
    verificationStatus: import('./types').BackendVerificationStatus,
    reviewerNotes?: string
  ): Promise<import('./types').BackendStudentLiquidityRecordResponse> {
    return this.request(`/api/v1/students/liquidity/${encodeURIComponent(recordId)}/verify`, {
      method: 'PATCH',
      body: JSON.stringify({
        verification_status: verificationStatus,
        reviewer_notes: reviewerNotes,
      }),
    });
  }

  // --- FlexiCredit Multi-Source Income Aggregation (Priority 2) ---

  async listIncomeSources(
    applicantProfileId?: string
  ): Promise<import('./types').BackendIncomeSourceResponse[]> {
    const query = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/income/sources${query}`, { method: 'GET' });
  }

  async createIncomeSource(
    payload: import('./types').BackendIncomeSourceCreate
  ): Promise<import('./types').BackendIncomeSourceResponse> {
    return this.request('/api/v1/income/sources', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async updateIncomeSource(
    sourceId: string,
    payload: import('./types').BackendIncomeSourceUpdate
  ): Promise<import('./types').BackendIncomeSourceResponse> {
    return this.request(`/api/v1/income/sources/${encodeURIComponent(sourceId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async listIncomeEvents(
    sourceId: string,
    limit = 100
  ): Promise<import('./types').BackendIncomeEventResponse[]> {
    return this.request(
      `/api/v1/income/sources/${encodeURIComponent(sourceId)}/events?limit=${limit}`,
      { method: 'GET' }
    );
  }

  async ingestIncomeEvent(
    sourceId: string,
    payload: import('./types').BackendIncomeEventCreate
  ): Promise<import('./types').BackendIncomeEventIngestResult> {
    return this.request(`/api/v1/income/sources/${encodeURIComponent(sourceId)}/events`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getIncomeSummary(
    applicantProfileId?: string
  ): Promise<import('./types').BackendIncomeSummaryResponse> {
    const query = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/income/summary${query}`, { method: 'GET' });
  }

  // --- FlexiCredit Income Scenario Simulation (Priority 3) ---

  async createIncomeSimulation(
    payload: import('./types').BackendSimulationRequest
  ): Promise<import('./types').BackendSimulationRunResponse> {
    return this.request('/api/v1/income/simulations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listIncomeSimulations(
    applicantProfileId?: string
  ): Promise<import('./types').BackendSimulationRunResponse[]> {
    const query = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/income/simulations${query}`, { method: 'GET' });
  }

  async getIncomeSimulation(
    simulationId: string
  ): Promise<import('./types').BackendSimulationRunResponse> {
    return this.request(`/api/v1/income/simulations/${encodeURIComponent(simulationId)}`, {
      method: 'GET',
    });
  }

  // --- FlexiCredit Dedicated Affordability Engine (Priority 4) ---

  async createAffordabilityAssessment(
    payload: import('./types').BackendAffordabilityAssessmentRequest
  ): Promise<import('./types').BackendAffordabilityAssessmentResponse> {
    return this.request('/api/v1/affordability/assessments', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listAffordabilityAssessments(
    applicantProfileId?: string
  ): Promise<import('./types').BackendAffordabilityAssessmentResponse[]> {
    const query = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/affordability/assessments${query}`, { method: 'GET' });
  }

  async getAffordabilityAssessment(
    assessmentId: string
  ): Promise<import('./types').BackendAffordabilityAssessmentResponse> {
    return this.request(`/api/v1/affordability/assessments/${encodeURIComponent(assessmentId)}`, {
      method: 'GET',
    });
  }

  // --- FlexiCredit Comparison Dashboard & Explainable Reports (Priority 5) ---

  async getFlexiCreditComparison(
    applicantProfileId?: string
  ): Promise<import('./types').BackendFlexiCreditComparisonResponse> {
    const query = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/flexicredit/comparison${query}`, { method: 'GET' });
  }

  async getFlexiCreditReport(
    assessmentId: string
  ): Promise<import('./types').BackendFlexiCreditComparisonResponse> {
    return this.request(`/api/v1/flexicredit/reports/${encodeURIComponent(assessmentId)}`, {
      method: 'GET',
    });
  }

  async downloadFlexiCreditReportPdf(assessmentId: string): Promise<Blob> {
    const url = `${this.baseUrl}/api/v1/flexicredit/reports/${encodeURIComponent(assessmentId)}/download`;
    const headers: Record<string, string> = {};
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }
    const res = await fetch(url, { method: 'GET', headers });
    if (!res.ok) {
      throw new ApiError('Failed to download FlexiCredit PDF report.', res.status);
    }
    return res.blob();
  }

  async listFlexiCreditDemoProfiles(): Promise<import('./types').BackendFlexiCreditDemoProfileSummary[]> {
    return this.request('/api/v1/flexicredit/demo-profiles', { method: 'GET' });
  }

  async provisionFlexiCreditDemoProfiles(): Promise<import('./types').BackendFlexiCreditDemoProfileSummary[]> {
    return this.request('/api/v1/flexicredit/demo-profiles/provision', { method: 'POST' });
  }

  async runReviewerFlexiCreditAnalysis(
    applicantProfileId: string,
    payload: import('./types').BackendFlexiCreditReviewerRunRequest
  ): Promise<import('./types').BackendFlexiCreditReviewerRunResponse> {
    return this.request(
      `/api/v1/flexicredit/demo-profiles/${encodeURIComponent(applicantProfileId)}/run-analysis`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  // --- FlexiCredit Adaptive Repayment Optimization (Priority 6) ---

  async createRepaymentOptimization(
    payload: import('./types').BackendRepaymentOptimizationRequest
  ): Promise<import('./types').BackendRepaymentOptimizationResponse> {
    return this.request('/api/v1/repayment/optimizations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listRepaymentOptimizations(
    applicantProfileId?: string
  ): Promise<import('./types').BackendRepaymentOptimizationResponse[]> {
    const q = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/repayment/optimizations${q}`, { method: 'GET' });
  }

  async getRepaymentOptimization(
    optimizationId: string
  ): Promise<import('./types').BackendRepaymentOptimizationResponse> {
    return this.request(`/api/v1/repayment/optimizations/${encodeURIComponent(optimizationId)}`, {
      method: 'GET',
    });
  }

  async getRepaymentPlanDetail(
    optimizationId: string,
    planId: string
  ): Promise<import('./types').BackendRepaymentPlanDetail> {
    return this.request(
      `/api/v1/repayment/optimizations/${encodeURIComponent(optimizationId)}/plans/${encodeURIComponent(planId)}`,
      { method: 'GET' }
    );
  }

  // --- FlexiCredit Early-Warning & Stress Monitoring (Priority 7) ---

  async runMonitoringEvaluation(payload: {
    applicant_profile_id?: string;
    as_of_date?: string;
    currency?: string;
  }): Promise<import('./types').BackendMonitoringEvaluationResponse> {
    return this.request('/api/v1/monitoring/evaluations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getMonitoringSummary(
    applicantProfileId?: string
  ): Promise<import('./types').BackendMonitoringSummaryResponse> {
    const q = applicantProfileId
      ? `?applicant_profile_id=${encodeURIComponent(applicantProfileId)}`
      : '';
    return this.request(`/api/v1/monitoring/summary${q}`, { method: 'GET' });
  }

  async listMonitoringWarnings(params?: {
    applicant_profile_id?: string;
    signal_code?: import('./types').BackendSignalCode;
    severity?: import('./types').BackendWarningSeverity;
    status?: import('./types').BackendWarningStatus;
  }): Promise<import('./types').BackendFinancialWarningResponse[]> {
    const qs = new URLSearchParams();
    if (params?.applicant_profile_id) qs.set('applicant_profile_id', params.applicant_profile_id);
    if (params?.signal_code) qs.set('signal_code', params.signal_code);
    if (params?.severity) qs.set('severity', params.severity);
    if (params?.status) qs.set('status', params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request(`/api/v1/monitoring/warnings${suffix}`, { method: 'GET' });
  }

  async getWarningHistory(
    warningId: string
  ): Promise<import('./types').BackendFinancialWarningEventResponse[]> {
    return this.request(`/api/v1/monitoring/warnings/${encodeURIComponent(warningId)}/history`, {
      method: 'GET',
    });
  }

  async acknowledgeMonitoringWarning(
    warningId: string,
    note?: string
  ): Promise<import('./types').BackendFinancialWarningResponse> {
    return this.request(
      `/api/v1/monitoring/warnings/${encodeURIComponent(warningId)}/acknowledge`,
      {
        method: 'POST',
        body: JSON.stringify({ note: note || null }),
      }
    );
  }

  async resolveMonitoringWarning(
    warningId: string,
    note?: string
  ): Promise<import('./types').BackendFinancialWarningResponse> {
    return this.request(
      `/api/v1/monitoring/warnings/${encodeURIComponent(warningId)}/resolve`,
      {
        method: 'POST',
        body: JSON.stringify({ note: note || null }),
      }
    );
  }

  async listMonitoringNotifications(params?: {
    applicant_profile_id?: string;
    unread_only?: boolean;
  }): Promise<import('./types').BackendWarningNotificationResponse[]> {
    const qs = new URLSearchParams();
    if (params?.applicant_profile_id) qs.set('applicant_profile_id', params.applicant_profile_id);
    if (params?.unread_only !== undefined) qs.set('unread_only', String(params.unread_only));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request(`/api/v1/monitoring/notifications${suffix}`, { method: 'GET' });
  }

  async markMonitoringNotificationRead(
    notificationId: string
  ): Promise<import('./types').BackendWarningNotificationResponse> {
    return this.request(
      `/api/v1/monitoring/notifications/${encodeURIComponent(notificationId)}/read`,
      { method: 'POST' }
    );
  }

  // --- FlexiCredit Multilingual Explanations & Worker Fairness (Priority 8) ---

  async getExplanationLocales(): Promise<import('./types').BackendExplanationLocalesResponse> {
    return this.request('/api/v1/explanations/meta/locales', { method: 'GET' });
  }

  async updateUser(
    userId: string,
    payload: { email?: string; password?: string; is_active?: boolean }
  ): Promise<UserResponse> {
    return this.request(`/api/v1/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async getLocalizedExplanation(
    domain: import('./types').BackendExplanationDomain,
    sourceId: string,
    locale: import('./types').BackendSupportedLocale = 'en'
  ): Promise<import('./types').BackendLocalizedExplanationResponse> {
    return this.request(
      `/api/v1/explanations/${encodeURIComponent(domain)}/${encodeURIComponent(sourceId)}?locale=${encodeURIComponent(locale)}`,
      { method: 'GET' }
    );
  }

  async createFairnessEvaluation(payload: {
    dataset_origin: 'REAL_PRODUCTION' | 'SYNTHETIC_BENCHMARK';
    min_sample_size?: number;
  }): Promise<import('./types').BackendFairnessEvaluationResponse> {
    return this.request('/api/v1/fairness/evaluations', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listFairnessEvaluations(): Promise<import('./types').BackendFairnessEvaluationResponse[]> {
    return this.request('/api/v1/fairness/evaluations', { method: 'GET' });
  }
}

// Singleton instance & factory
export const api: ParakhApiClient = new ParakhApiClient();

export function createApiClient(config?: ApiClientConfig): ParakhApiClient {
  return new ParakhApiClient(config);
}
