'use client';

import React, { Suspense, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  GraduationCap,
  Wallet,
  Receipt,
  PiggyBank,
  ShieldCheck,
  Plus,
  Trash2,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Sparkles,
  FileText,
} from 'lucide-react';
import {
  api,
  type BackendExpenseCategory,
  type BackendEvidenceProvenance,
  type BackendFundingFrequency,
  type BackendFundingSourceType,
  type BackendLiquidityType,
  type BackendStudentExpenseRecordResponse,
  type BackendStudentFinancialSummary,
  type BackendStudentFundingRecordResponse,
  type BackendStudentLiquidityRecordResponse,
  type BackendStudentProfileResponse,
} from '@parakh/api';
import { useAuth } from '@/components/auth/AuthContext';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

type TabKey = 'summary' | 'academic' | 'funding' | 'expenses' | 'liquidity' | 'apply';

const SOURCE_LABELS: Record<BackendFundingSourceType, string> = {
  SCHOLARSHIP: 'Scholarship',
  GRANT: 'Grant',
  INTERNSHIP_STIPEND: 'Internship Stipend',
  PART_TIME_INCOME: 'Part-Time Income',
  FAMILY_SUPPORT: 'Family Support',
  OTHER_RECURRING_SUPPORT: 'Other Recurring Support',
};

const FREQ_LABELS: Record<BackendFundingFrequency, string> = {
  ONE_TIME: 'One-time',
  WEEKLY: 'Weekly',
  MONTHLY: 'Monthly',
  QUARTERLY: 'Quarterly',
  SEMESTER: 'Per Semester',
  ANNUAL: 'Annual',
};

const formatINR = (val: string | number | null | undefined) => {
  const num = Number(val ?? 0);
  if (Number.isNaN(num)) return '₹0';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(num);
};

function StudentWorkspaceContent() {
  const { user } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = searchParams.get('tab') as TabKey | null;
  const [activeTab, setActiveTab] = useState<TabKey>(
    initialTab && ['summary', 'academic', 'funding', 'expenses', 'liquidity', 'apply'].includes(initialTab)
      ? initialTab
      : 'summary'
  );

  // Derive tab from URL query param cleanly without synchronous setState in an effect
  const tabParamRaw = searchParams.get('tab') as TabKey | null;
  const validTabFromUrl =
    tabParamRaw && ['summary', 'academic', 'funding', 'expenses', 'liquidity', 'apply'].includes(tabParamRaw)
      ? tabParamRaw
      : null;
  const [prevUrlTab, setPrevUrlTab] = useState<TabKey | null>(validTabFromUrl);
  if (validTabFromUrl !== prevUrlTab) {
    setPrevUrlTab(validTabFromUrl);
    if (validTabFromUrl) {
      setActiveTab(validTabFromUrl);
    } else if (activeTab === 'apply') {
      setActiveTab('summary');
    }
  }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [profile, setProfile] = useState<BackendStudentProfileResponse | null>(null);
  const [summary, setSummary] = useState<BackendStudentFinancialSummary | null>(null);
  const [funding, setFunding] = useState<BackendStudentFundingRecordResponse[]>([]);
  const [expenses, setExpenses] = useState<BackendStudentExpenseRecordResponse[]>([]);
  const [liquidity, setLiquidity] = useState<BackendStudentLiquidityRecordResponse[]>([]);

  // Academic form
  const [institutionName, setInstitutionName] = useState('');
  const [institutionType, setInstitutionType] = useState('UNIVERSITY');
  const [course, setCourse] = useState('');
  const [degree, setDegree] = useState('');
  const [academicYear, setAcademicYear] = useState('1');
  const [semester, setSemester] = useState('1');
  const [enrolmentStatus, setEnrolmentStatus] = useState('ENROLLED');
  const [expectedGraduation, setExpectedGraduation] = useState('');
  const [city, setCity] = useState('');
  const [repaymentSource, setRepaymentSource] = useState('');

  // Funding form
  const [fType, setFType] = useState<BackendFundingSourceType>('SCHOLARSHIP');
  const [fProvider, setFProvider] = useState('');
  const [fAmount, setFAmount] = useState('');
  const [fFreq, setFFreq] = useState<BackendFundingFrequency>('MONTHLY');
  const [fContinuity, setFContinuity] = useState('MEDIUM');
  const [fProv, setFProv] = useState<BackendEvidenceProvenance>('SELF_DECLARED');
  const [fEvidenceRef, setFEvidenceRef] = useState('');

  // Expense form
  const [eCategory, setECategory] = useState<BackendExpenseCategory>('LIVING');
  const [eDesc, setEDesc] = useState('');
  const [eAmount, setEAmount] = useState('');
  const [eFreq, setEFreq] = useState<BackendFundingFrequency>('MONTHLY');
  const [eDebt, setEDebt] = useState(false);

  // Liquidity form
  const [lType, setLType] = useState<BackendLiquidityType>('SAVINGS');
  const [lDesc, setLDesc] = useState('');
  const [lBalance, setLBalance] = useState('');
  const [lAsOfDate, setLAsOfDate] = useState(() => new Date().toISOString().slice(0, 10));

  // Application & assessment form
  const [loanAmount, setLoanAmount] = useState('25000');
  const [loanPurpose, setLoanPurpose] = useState('Laptop & Course Equipment');
  const [loanMonths, setLoanMonths] = useState('12');
  const [consentChecked, setConsentChecked] = useState(false);
  const [submittingApp, setSubmittingApp] = useState(false);
  const [assessmentResult, setAssessmentResult] = useState<Record<string, unknown> | null>(null);
  const [lastSubmittedAppId, setLastSubmittedAppId] = useState<string | null>(null);
  const [evidenceRequests, setEvidenceRequests] = useState<
    Array<{ applicationId: string; loanPurpose: string; notes: string; createdAt: string }>
  >([]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Segment isolation: redirect GIG_WORKER applicants to their dedicated gig dashboard
      if (user?.id) {
        try {
          const ap = await api.getApplicantByUserId(user.id);
          if (ap && ap.applicant_segment === 'GIG_WORKER') {
            router.replace('/user/dashboard');
            return;
          }
        } catch {
          // No applicant profile yet — allow student onboarding
        }
      }
      const sp = await api.getMyStudentProfile();
      setProfile(sp);
      if (sp) {
        setInstitutionName(sp.institution_name);
        setInstitutionType(sp.institution_type || 'UNIVERSITY');
        setCourse(sp.course_or_programme);
        setDegree(sp.degree || '');
        setAcademicYear(sp.academic_year ? String(sp.academic_year) : '');
        setSemester(sp.semester ? String(sp.semester) : '');
        setEnrolmentStatus(sp.enrolment_status || 'ENROLLED');
        setExpectedGraduation(sp.expected_graduation_date || '');
        setCity(sp.city || '');
        setRepaymentSource(sp.expected_repayment_source || '');

        const [sum, fund, exp, liq] = await Promise.all([
          api.getStudentFinancialSummary(sp.id),
          api.listStudentFunding(sp.id),
          api.listStudentExpenses(sp.id),
          api.listStudentLiquidity(sp.id),
        ]);
        setSummary(sum);
        setFunding(fund);
        setExpenses(exp);
        setLiquidity(liq);

        // Fetch any reviewer requests for additional verification evidence on student applications
        try {
          const apps = await api.getApplicationsByApplicant(sp.applicant_profile_id);
          const pendingRequests: Array<{
            applicationId: string;
            loanPurpose: string;
            notes: string;
            createdAt: string;
          }> = [];
          await Promise.all(
            (apps || []).map(async (app) => {
              try {
                const reviews = await api.getReviewsByApplication(app.id);
                if (reviews.length > 0 && reviews[0].outcome === 'ADDITIONAL_INFORMATION_REQUIRED') {
                  pendingRequests.push({
                    applicationId: app.id,
                    loanPurpose: app.loan_purpose || 'Student Credit Application',
                    notes: reviews[0].notes || 'Reviewer requested additional verification evidence.',
                    createdAt: reviews[0].created_at,
                  });
                }
              } catch {
                // Non-blocking
              }
            })
          );
          setEvidenceRequests(pendingRequests);
        } catch {
          setEvidenceRequests([]);
        }
      } else {
        setActiveTab('academic');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load student profile.');
    } finally {
      setLoading(false);
    }
  }, [user, router]);

  useEffect(() => {
    if (!user?.id) return;
    let active = true;
    const run = async () => {
      if (active) await loadAll();
    };
    void run();
    return () => {
      active = false;
    };
  }, [user?.id, loadAll]);

  const handleSaveAcademic = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        institution_name: institutionName.trim(),
        institution_type: institutionType || null,
        course_or_programme: course.trim(),
        degree: degree.trim() || null,
        academic_year: academicYear ? Number(academicYear) : null,
        semester: semester ? Number(semester) : null,
        enrolment_status: enrolmentStatus,
        expected_graduation_date: expectedGraduation || null,
        city: city.trim() || null,
        expected_repayment_source: repaymentSource.trim() || null,
      };
      if (profile) {
        await api.updateStudentProfile(profile.id, payload);
        setSuccess('Academic profile updated.');
      } else {
        await api.createStudentProfile(payload);
        setSuccess('Student academic profile created! You are now enrolled in the STUDENT segment.');
      }
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save academic profile.');
    }
  };

  const handleAddFunding = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setError(null);
    setSuccess(null);
    try {
      await api.createStudentFunding(profile.id, {
        source_type: fType,
        provider_or_source: fProvider.trim(),
        amount: Number(fAmount),
        frequency: fFreq,
        expected_continuity: fContinuity,
        evidence_provenance: fProv,
        evidence_reference: fEvidenceRef.trim() || null,
        is_active: true,
      });
      setFProvider('');
      setFAmount('');
      setFEvidenceRef('');
      setSuccess('Funding source added and normalized.');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add funding record.');
    }
  };

  const handleAddExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setError(null);
    setSuccess(null);
    try {
      await api.createStudentExpense(profile.id, {
        category: eCategory,
        description: eDesc.trim(),
        amount: Number(eAmount),
        frequency: eFreq,
        is_debt_obligation: eCategory === 'LOAN_REPAYMENT' || eDebt,
        evidence_provenance: 'SELF_DECLARED',
      });
      setEDesc('');
      setEAmount('');
      setEDebt(false);
      setSuccess('Expense record added.');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add expense record.');
    }
  };

  const handleAddLiquidity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setError(null);
    setSuccess(null);
    try {
      await api.createStudentLiquidity(profile.id, {
        reserve_type: lType,
        description: lDesc.trim(),
        balance: Number(lBalance),
        as_of_date: lAsOfDate || null,
        evidence_provenance: 'SELF_DECLARED',
      });
      setLDesc('');
      setLBalance('');
      setSuccess('Liquidity reserve recorded (tracked separately from recurring income).');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add liquidity record.');
    }
  };

  const handleApplyAndAssess = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    if (!consentChecked) {
      setError('Please grant explicit DPDP consent before running your student credit assessment.');
      return;
    }
    setSubmittingApp(true);
    setError(null);
    setSuccess(null);
    try {
      const app = await api.createApplication({
        applicant_profile_id: profile.applicant_profile_id,
        requested_loan_amount: Number(loanAmount),
        loan_purpose: loanPurpose.trim(),
        preferred_repayment_period: Number(loanMonths),
      });
      await api.createConsent({
        application_id: app.id,
        applicant_profile_id: profile.applicant_profile_id,
        data_source: 'FINANCIAL_ACTIVITY',
        granted: true,
        purpose: 'CREDORA student alternative credit assessment',
      });
      const result = await api.triggerAssessment(app.id);
      setLastSubmittedAppId(app.id);
      setAssessmentResult(result as unknown as Record<string, unknown>);
      // Send application to reviewer queue with appropriate status
      try {
        const nextStatus = result.risk_level === 'INSUFFICIENT' ? 'MANUAL_REVIEW' : 'SUBMITTED';
        await api.updateApplicationStatus(app.id, nextStatus);
      } catch {
        // Non-blocking if backend already transitioned status
      }
      setSuccess(
        result.risk_level === 'INSUFFICIENT'
          ? 'Application submitted and routed to the Reviewer Queue for manual review.'
          : 'Student assessment completed and sent to the Reviewer Queue!'
      );
      // Silently refresh summary without unmounting the newly displayed assessment result card
      try {
        const updatedSum = await api.getStudentFinancialSummary(profile.id);
        setSummary(updatedSum);
      } catch {
        // Non-blocking
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not complete student application & assessment.');
    } finally {
      setSubmittingApp(false);
    }
  };

  const tabs: { key: TabKey; label: string; icon: React.ElementType }[] = [
    { key: 'summary', label: 'Summary', icon: Sparkles },
    { key: 'academic', label: 'Academic Profile', icon: GraduationCap },
    { key: 'funding', label: 'Funding & Income', icon: Wallet },
    { key: 'expenses', label: 'Expenses', icon: Receipt },
    { key: 'liquidity', label: 'Savings', icon: PiggyBank },
    { key: 'apply', label: 'Apply & Assess', icon: ShieldCheck },
  ];

  if (loading) {
    return (
      <div className="p-8 max-w-6xl mx-auto">
        <Card className="p-10 text-center space-y-2">
          <GraduationCap className="size-8 mx-auto text-foreground-secondary animate-pulse" />
          <p className="text-sm font-medium text-foreground">Loading CREDORA Student Workspace...</p>
        </Card>
      </div>
    );
  }

  return (
    <div className="p-6 md:p-8 max-w-6xl mx-auto space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border pb-5">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-xs font-semibold">
              <GraduationCap className="size-3.5 mr-1" />
              STUDENT SEGMENT
            </Badge>
            {summary && (
              <>
                <Badge variant="secondary" className="text-xs">
                  Profile Completion: {summary.profile_completion_percent}%
                </Badge>
                {summary.evidence_sufficiency && (
                  <Badge variant={summary.evidence_sufficiency === 'SUFFICIENT_EVIDENCE' ? 'default' : 'outline'} className="text-xs">
                    {summary.evidence_sufficiency}
                  </Badge>
                )}
              </>
            )}
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Student Financial Identity & Assessment
          </h1>
          <p className="text-sm text-foreground-secondary">
            Build your credit profile with academic info, scholarships, stipends, family support, and savings. No gig telemetry or bureau history required.
          </p>
        </div>
        <Link href="/user/applications">
          <Button variant="outline" size="sm">
            <FileText className="size-4 mr-1.5" />
            My Applications
          </Button>
        </Link>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl border border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400 text-sm flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {success && (
        <div className="p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 text-sm flex items-center gap-2">
          <CheckCircle2 className="size-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* Reviewer Verification Evidence Requests Banner */}
      {evidenceRequests.length > 0 && (
        <div className="space-y-3">
          {evidenceRequests.map((req) => (
            <Card
              key={req.applicationId}
              className="p-4 sm:p-5 border border-amber-500/40 bg-amber-500/10 space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertCircle className="size-4.5 text-amber-600 dark:text-amber-400 shrink-0" />
                  <h2 className="text-sm sm:text-base font-bold text-foreground">
                    Action Required: Reviewer Requested Verification Evidence
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="text-xs font-medium">
                    {req.loanPurpose}
                  </Badge>
                  <Badge variant="outline" className="text-[11px] font-mono">
                    #{req.applicationId.substring(0, 8)}
                  </Badge>
                </div>
              </div>
              <div className="text-sm text-foreground whitespace-pre-line bg-surface/80 rounded-xl p-3 border border-border/70">
                {req.notes}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-foreground-secondary">
                <span>Requested: {new Date(req.createdAt).toLocaleString()}</span>
                <Link href={`/user/applications/${req.applicationId}`}>
                  <Button size="sm" variant="outline" className="h-8 text-xs">
                    View Application & Respond
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.key;
          return (
            <button
              key={t.key}
              type="button"
              onClick={() => setActiveTab(t.key)}
              disabled={!profile && t.key !== 'academic'}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border transition-colors ${
                active
                  ? 'bg-foreground text-background border-foreground'
                  : 'bg-surface border-border text-foreground-secondary hover:text-foreground disabled:opacity-40'
              }`}
            >
              <Icon className="size-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* Summary Tab */}
      {activeTab === 'summary' && summary && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5 space-y-1">
              <p className="text-xs font-medium text-foreground-secondary">Monthly Recurring Support</p>
              <p className="text-2xl font-bold text-foreground">{formatINR(summary.total_monthly_recurring_support)}</p>
              <p className="text-xs text-foreground-muted">{summary.active_funding_source_count} active source(s)</p>
            </Card>
            <Card className="p-5 space-y-1">
              <p className="text-xs font-medium text-foreground-secondary">Monthly Expenses</p>
              <p className="text-2xl font-bold text-foreground">{formatINR(summary.total_monthly_expenses)}</p>
              <p className="text-xs text-foreground-muted">Debt obligations: {formatINR(summary.monthly_debt_obligations)}</p>
            </Card>
            <Card className="p-5 space-y-1">
              <p className="text-xs font-medium text-foreground-secondary">Monthly Disposable Funds</p>
              <p className="text-2xl font-bold text-foreground">{formatINR(summary.monthly_disposable_funds)}</p>
              <p className="text-xs text-foreground-muted">
                Coverage: {summary.expense_coverage_ratio ? `${Number(summary.expense_coverage_ratio).toFixed(2)}x` : 'N/A'}
              </p>
            </Card>
            <Card className="p-5 space-y-1">
              <p className="text-xs font-medium text-foreground-secondary">Liquid Reserves (Savings)</p>
              <p className="text-2xl font-bold text-foreground">{formatINR(summary.total_liquid_reserves)}</p>
              <p className="text-xs text-foreground-muted">
                Buffer: {summary.liquidity_buffer_months ? `${Number(summary.liquidity_buffer_months).toFixed(1)} mo` : 'N/A'}
              </p>
            </Card>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card className="p-5 space-y-3">
              <h2 className="font-semibold text-foreground">Funding Breakdown (Normalized Monthly)</h2>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-foreground-secondary">Earned Income (Internships / Part-Time)</span>
                  <span className="font-medium">{formatINR(summary.earned_monthly_income)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-foreground-secondary">Scholarships & Grants</span>
                  <span className="font-medium">{formatINR(summary.scholarship_and_grant_monthly)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-foreground-secondary">Recurring Family Support</span>
                  <span className="font-medium">{formatINR(summary.recurring_family_support)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-foreground-secondary">Other Recurring Support</span>
                  <span className="font-medium">{formatINR(summary.other_recurring_support)}</span>
                </div>
                <div className="pt-2 border-t border-border flex justify-between text-xs text-foreground-muted">
                  <span>One-time Awards (excluded from monthly income)</span>
                  <span>{formatINR(summary.one_time_funding_total)}</span>
                </div>
              </div>
            </Card>

            <Card className="p-5 space-y-3">
              <h2 className="font-semibold text-foreground">Evidence Completeness & Missing Info</h2>
              {summary.category_verification && (
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {Object.entries(summary.category_verification).map(([cat, info]) => (
                    <Badge key={cat} variant={info.is_verified ? 'default' : 'outline'}>
                      {cat.replace(/_/g, ' ')}: {info.is_verified ? 'Verified' : `${info.verified_count}/${info.eligible_count} Verified`}
                    </Badge>
                  ))}
                </div>
              )}
              <div className="flex flex-wrap gap-2 text-xs">
                {Object.entries(summary.provenance_breakdown).map(([k, v]) => (
                  <Badge key={k} variant="outline">
                    {k}: {v}
                  </Badge>
                ))}
              </div>
              {summary.missing_information.length > 0 ? (
                <ul className="list-disc list-inside text-sm text-foreground-secondary space-y-1">
                  {summary.missing_information.map((m) => (
                    <li key={m}>{m}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-emerald-600 dark:text-emerald-400">
                  All key student financial profile sections are populated.
                </p>
              )}
              <Button size="sm" onClick={() => setActiveTab('apply')} className="mt-2">
                Apply & Run Assessment
                <ArrowRight className="size-4 ml-1.5" />
              </Button>
            </Card>
          </div>
        </div>
      )}

      {/* Academic Profile Tab */}
      {activeTab === 'academic' && (
        <Card className="p-6">
          <form onSubmit={handleSaveAcademic} className="space-y-4">
            <h2 className="text-lg font-semibold text-foreground">
              {profile ? 'Update Academic Profile' : 'Create Student Academic Profile'}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Institution Name *</label>
                <Input required value={institutionName} onChange={(e) => setInstitutionName(e.target.value)} placeholder="e.g. National Institute of Technology" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Institution Type</label>
                <Input value={institutionType} onChange={(e) => setInstitutionType(e.target.value)} placeholder="UNIVERSITY / COLLEGE / INSTITUTE" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Course / Programme *</label>
                <Input required value={course} onChange={(e) => setCourse(e.target.value)} placeholder="e.g. Computer Science & Engineering" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Degree</label>
                <Input value={degree} onChange={(e) => setDegree(e.target.value)} placeholder="e.g. B.Tech / MBA / M.Sc" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Academic Year</label>
                <Input type="number" min={1} max={10} value={academicYear} onChange={(e) => setAcademicYear(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Semester</label>
                <Input type="number" min={1} max={20} value={semester} onChange={(e) => setSemester(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Enrolment Status</label>
                <Input value={enrolmentStatus} onChange={(e) => setEnrolmentStatus(e.target.value)} placeholder="ENROLLED" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Expected Graduation Date</label>
                <Input type="date" value={expectedGraduation} onChange={(e) => setExpectedGraduation(e.target.value)} />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">City</label>
                <Input value={city} onChange={(e) => setCity(e.target.value)} placeholder="e.g. Pune" />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-secondary">Expected Repayment Source</label>
                <Input value={repaymentSource} onChange={(e) => setRepaymentSource(e.target.value)} placeholder="e.g. Internship stipend & scholarship" />
              </div>
            </div>
            <Button type="submit">{profile ? 'Save Changes' : 'Create Student Profile'}</Button>
          </form>
        </Card>
      )}

      {/* Funding Tab */}
      {activeTab === 'funding' && profile && (
        <div className="space-y-6">
          <Card className="p-6">
            <form onSubmit={handleAddFunding} className="space-y-4">
              <h2 className="text-lg font-semibold text-foreground">Add Funding or Income Source</h2>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Source Type</label>
                  <select value={fType} onChange={(e) => setFType(e.target.value as BackendFundingSourceType)} className="w-full h-10 rounded-lg border border-border bg-background px-3 text-sm">
                    {Object.entries(SOURCE_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>{v}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Provider / Source *</label>
                  <Input required value={fProvider} onChange={(e) => setFProvider(e.target.value)} placeholder="e.g. Merit Scholarship" />
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Amount (INR) *</label>
                  <Input required type="number" min={1} value={fAmount} onChange={(e) => setFAmount(e.target.value)} placeholder="8000" />
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Frequency</label>
                  <select value={fFreq} onChange={(e) => setFFreq(e.target.value as BackendFundingFrequency)} className="w-full h-10 rounded-lg border border-border bg-background px-3 text-sm">
                    {Object.entries(FREQ_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>{v}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Expected Continuity</label>
                  <select value={fContinuity} onChange={(e) => setFContinuity(e.target.value)} className="w-full h-10 rounded-lg border border-border bg-background px-3 text-sm">
                    <option value="HIGH">High</option>
                    <option value="MEDIUM">Medium</option>
                    <option value="LOW">Low</option>
                    <option value="UNKNOWN">Unknown</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Evidence Provenance</label>
                  <select value={fProv} onChange={(e) => setFProv(e.target.value as BackendEvidenceProvenance)} className="w-full h-10 rounded-lg border border-border bg-background px-3 text-sm">
                    <option value="SELF_DECLARED">Self-Declared</option>
                    <option value="DOCUMENT_UPLOADED">Document Uploaded</option>
                    <option value="SYNTHETIC_TEST_DATA">Synthetic Test Data</option>
                  </select>
                </div>
              </div>
              <Input value={fEvidenceRef} onChange={(e) => setFEvidenceRef(e.target.value)} placeholder="Optional evidence reference (award letter ID / document note)" />
              <Button type="submit" size="sm"><Plus className="size-4 mr-1.5" />Add Funding Source</Button>
            </form>
          </Card>

          <Card className="p-5 space-y-3">
            <h3 className="font-semibold text-foreground">Recorded Sources ({funding.length})</h3>
            {funding.length === 0 ? (
              <p className="text-sm text-foreground-muted">No funding records yet.</p>
            ) : (
              <div className="space-y-2">
                {funding.map((rec) => (
                  <div
                    key={rec.id}
                    className={`flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl border ${
                      rec.verification_status === 'REJECTED'
                        ? 'border-red-500/40 bg-red-500/5 opacity-80'
                        : 'border-border'
                    }`}
                  >
                    <div>
                      <p className="font-medium text-sm text-foreground">{rec.provider_or_source}</p>
                      <div className="flex flex-wrap gap-1.5 mt-1">
                        <Badge variant="secondary">{SOURCE_LABELS[rec.source_type]}</Badge>
                        <Badge variant="outline">{formatINR(rec.amount)} / {FREQ_LABELS[rec.frequency]}</Badge>
                        <Badge variant="outline">Provenance: {rec.evidence_provenance}</Badge>
                        <Badge variant={rec.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                          {rec.verification_status}
                        </Badge>
                      </div>
                      {rec.verification_status === 'REJECTED' && (
                        <p className="text-xs text-destructive mt-1">Excluded from assessment calculations.</p>
                      )}
                    </div>
                    <Button variant="ghost" size="sm" onClick={async () => { await api.deleteStudentFunding(rec.id); await loadAll(); }}>
                      <Trash2 className="size-4 text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Expenses Tab */}
      {activeTab === 'expenses' && profile && (
        <div className="space-y-6">
          <Card className="p-6">
            <form onSubmit={handleAddExpense} className="space-y-4">
              <h2 className="text-lg font-semibold text-foreground">Add Expense or Obligation</h2>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <select value={eCategory} onChange={(e) => setECategory(e.target.value as BackendExpenseCategory)} className="h-10 rounded-lg border border-border bg-background px-3 text-sm">
                  <option value="LIVING">Living Expense</option>
                  <option value="EDUCATION">Education Expense</option>
                  <option value="LOAN_REPAYMENT">Existing Loan Repayment</option>
                  <option value="OTHER_OBLIGATION">Other Obligation</option>
                </select>
                <Input required value={eDesc} onChange={(e) => setEDesc(e.target.value)} placeholder="Description (e.g. Hostel)" />
                <Input required type="number" min={0} value={eAmount} onChange={(e) => setEAmount(e.target.value)} placeholder="Amount (INR)" />
                <select value={eFreq} onChange={(e) => setEFreq(e.target.value as BackendFundingFrequency)} className="h-10 rounded-lg border border-border bg-background px-3 text-sm">
                  <option value="MONTHLY">Monthly</option>
                  <option value="QUARTERLY">Quarterly</option>
                  <option value="SEMESTER">Per Semester</option>
                  <option value="ANNUAL">Annual</option>
                </select>
              </div>
              <Button type="submit" size="sm"><Plus className="size-4 mr-1.5" />Add Expense</Button>
            </form>
          </Card>
          <Card className="p-5 space-y-2">
            {expenses.length === 0 ? (
              <p className="text-sm text-foreground-muted">No expenses recorded yet.</p>
            ) : (
              expenses.map((rec) => (
                <div
                  key={rec.id}
                  className={`flex items-center justify-between p-3 rounded-xl border ${
                    rec.verification_status === 'REJECTED'
                      ? 'border-red-500/40 bg-red-500/5 opacity-80'
                      : 'border-border'
                  }`}
                >
                  <div>
                    <p className="font-medium text-sm">{rec.description}</p>
                    <p className="text-xs text-foreground-muted">{rec.category} • {formatINR(rec.amount)} / {FREQ_LABELS[rec.frequency]}</p>
                    <div className="flex flex-wrap gap-1.5 mt-1">
                      <Badge variant="outline">Provenance: {rec.evidence_provenance}</Badge>
                      <Badge variant={rec.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                        {rec.verification_status}
                      </Badge>
                    </div>
                  </div>
                  <Button variant="ghost" size="sm" onClick={async () => { await api.deleteStudentExpense(rec.id); await loadAll(); }}>
                    <Trash2 className="size-4 text-destructive" />
                  </Button>
                </div>
              ))
            )}
          </Card>
        </div>
      )}

      {/* Liquidity Tab */}
      {activeTab === 'liquidity' && profile && (
        <div className="space-y-6">
          <Card className="p-6">
            <form onSubmit={handleAddLiquidity} className="space-y-4">
              <h2 className="text-lg font-semibold text-foreground">Add Savings or Liquid Reserve</h2>
              <p className="text-xs text-foreground-muted">Savings are evaluated as a liquidity buffer and are never counted as recurring monthly income.</p>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <select value={lType} onChange={(e) => setLType(e.target.value as BackendLiquidityType)} className="h-10 rounded-lg border border-border bg-background px-3 text-sm">
                  <option value="SAVINGS">Savings Account</option>
                  <option value="LIQUID_RESERVE">Liquid Reserve</option>
                  <option value="FIXED_DEPOSIT_ACCESSIBLE">Accessible FD</option>
                  <option value="OTHER_RESERVE">Other Reserve</option>
                </select>
                <Input required value={lDesc} onChange={(e) => setLDesc(e.target.value)} placeholder="Description" />
                <Input required type="number" min={0} value={lBalance} onChange={(e) => setLBalance(e.target.value)} placeholder="Current Balance (INR)" />
                <Input required type="date" value={lAsOfDate} onChange={(e) => setLAsOfDate(e.target.value)} title="Balance as-of date (must be within 90 days)" />
              </div>
              <Button type="submit" size="sm"><Plus className="size-4 mr-1.5" />Add Reserve</Button>
            </form>
          </Card>
          <Card className="p-5 space-y-2">
            {liquidity.length === 0 ? (
              <p className="text-sm text-foreground-muted">No savings or reserves recorded yet.</p>
            ) : (
              liquidity.map((rec) => (
                <div
                  key={rec.id}
                  className={`flex items-center justify-between p-3 rounded-xl border ${
                    rec.verification_status === 'REJECTED'
                      ? 'border-red-500/40 bg-red-500/5 opacity-80'
                      : 'border-border'
                  }`}
                >
                  <div>
                    <p className="font-medium text-sm">{rec.description}</p>
                    <p className="text-xs text-foreground-muted">{rec.reserve_type} • {formatINR(rec.balance)}</p>
                    <div className="flex flex-wrap gap-1.5 mt-1">
                      <Badge variant="outline">Provenance: {rec.evidence_provenance}</Badge>
                      <Badge variant={rec.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                        {rec.verification_status}
                      </Badge>
                    </div>
                  </div>
                  <Button variant="ghost" size="sm" onClick={async () => { await api.deleteStudentLiquidity(rec.id); await loadAll(); }}>
                    <Trash2 className="size-4 text-destructive" />
                  </Button>
                </div>
              ))
            )}
          </Card>
        </div>
      )}

      {/* Apply & Assess Tab */}
      {activeTab === 'apply' && profile && (
        <div className="space-y-6">
          <Card className="p-6">
            <form onSubmit={handleApplyAndAssess} className="space-y-4">
              <h2 className="text-lg font-semibold text-foreground">Submit Student Credit Application & Run Assessment</h2>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Requested Amount (INR)</label>
                  <Input required type="number" min={1000} value={loanAmount} onChange={(e) => setLoanAmount(e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Purpose</label>
                  <Input required value={loanPurpose} onChange={(e) => setLoanPurpose(e.target.value)} />
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-secondary">Repayment Period (months)</label>
                  <Input required type="number" min={3} max={60} value={loanMonths} onChange={(e) => setLoanMonths(e.target.value)} />
                </div>
              </div>
              <label className="flex items-start gap-2.5 text-sm text-foreground-secondary cursor-pointer">
                <input type="checkbox" checked={consentChecked} onChange={(e) => setConsentChecked(e.target.checked)} className="mt-1" />
                <span>
                  I grant explicit consent for CREDORA to evaluate my student academic and financial support profile using its explainable student assessment engine. I understand this is a decision-support assessment, not a guaranteed loan approval.
                </span>
              </label>
              <Button type="submit" disabled={submittingApp}>
                {submittingApp ? 'Running Student Assessment...' : 'Submit & Run CREDORA Assessment'}
              </Button>
            </form>
          </Card>

          {assessmentResult && (
            <Card className="p-6 space-y-4 border-emerald-500/30">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-lg font-bold text-foreground">Experimental Student Assessment Result</h3>
                  <p className="text-xs text-foreground-muted">
                    Rule-based internal assessment index (NOT a bureau credit score or calibrated default probability).
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Badge variant="outline">
                    Sufficiency: {String(((assessmentResult.explanation || {}) as Record<string, unknown>).evidence_sufficiency || 'UNKNOWN')}
                  </Badge>
                  <Badge>
                    {assessmentResult.credit_score != null
                      ? `Risk Tier: ${String(assessmentResult.risk_level)}`
                      : 'No Score Issued'}
                  </Badge>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-3 rounded-xl bg-surface-highlight">
                  <p className="text-xs text-foreground-secondary">Experimental Assessment Index</p>
                  <p className="text-2xl font-bold">
                    {assessmentResult.credit_score != null ? String(assessmentResult.credit_score) : 'Insufficient Evidence'}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-surface-highlight">
                  <p className="text-xs text-foreground-secondary">Assessment Status</p>
                  <p className="text-sm font-semibold">{String(assessmentResult.assessment_status)}</p>
                </div>
                <div className="p-3 rounded-xl bg-surface-highlight">
                  <p className="text-xs text-foreground-secondary">Methodology</p>
                  <p className="text-sm font-semibold">
                    credora-student-deterministic v{String(((assessmentResult.explanation || {}) as Record<string, unknown>).methodology_version || '1.2.0')}
                  </p>
                </div>
              </div>
              {Boolean(((assessmentResult.explanation || {}) as Record<string, unknown>).repayment_estimate_note) && (
                <p className="text-xs text-foreground-muted border-t border-border pt-2">
                  Repayment Estimate Note: {String(((assessmentResult.explanation || {}) as Record<string, unknown>).repayment_estimate_note)}
                </p>
              )}
              {lastSubmittedAppId && (
                <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                  <Link href={`/user/results/${lastSubmittedAppId}`}>
                    <Button size="sm">View Full Assessment Report</Button>
                  </Link>
                  <Link href={`/user/applications/${lastSubmittedAppId}`}>
                    <Button size="sm" variant="outline">View Application Status</Button>
                  </Link>
                </div>
              )}
              {(() => {
                const exp = (assessmentResult.explanation || {}) as Record<string, unknown>;
                const pos = Array.isArray(exp.positive_factors) ? exp.positive_factors : [];
                const risks = Array.isArray(exp.risk_factors) ? exp.risk_factors : [];
                const recs = Array.isArray(exp.recommendations) ? exp.recommendations : [];
                const lims = Array.isArray(exp.limitations) ? exp.limitations : [];
                return (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                    <div>
                      <p className="font-semibold mb-1">Positive Factors</p>
                      <ul className="list-disc list-inside text-foreground-secondary space-y-1">
                        {pos.length ? pos.map((p, i) => <li key={i}>{String(p)}</li>) : <li>None recorded yet</li>}
                      </ul>
                    </div>
                    <div>
                      <p className="font-semibold mb-1">Risk Factors</p>
                      <ul className="list-disc list-inside text-foreground-secondary space-y-1">
                        {risks.length ? risks.map((r, i) => <li key={i}>{String(r)}</li>) : <li>No major risks flagged</li>}
                      </ul>
                    </div>
                    <div>
                      <p className="font-semibold mb-1">Recommendations</p>
                      <ul className="list-disc list-inside text-foreground-secondary space-y-1">
                        {recs.length ? recs.map((r, i) => <li key={i}>{String(r)}</li>) : <li>Profile looks balanced</li>}
                      </ul>
                    </div>
                    <div>
                      <p className="font-semibold mb-1">Limitations</p>
                      <ul className="list-disc list-inside text-foreground-secondary space-y-1">
                        {lims.map((l, i) => <li key={i}>{String(l)}</li>)}
                      </ul>
                    </div>
                  </div>
                );
              })()}
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

export default function StudentWorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="p-8 max-w-6xl mx-auto">
          <Card className="p-10 text-center text-sm text-foreground-secondary">
            Loading CREDORA Student Workspace...
          </Card>
        </div>
      }
    >
      <StudentWorkspaceContent />
    </Suspense>
  );
}
