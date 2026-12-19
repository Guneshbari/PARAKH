'use client';

import React, { useState } from 'react';
import {
  GraduationCap,
  Search,
  CheckCircle2,
  XCircle,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react';
import {
  api,
  type BackendStudentDossierResponse,
  type BackendVerificationStatus,
} from '@parakh/api';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

const formatINR = (val: string | number | null | undefined) => {
  const num = Number(val ?? 0);
  if (Number.isNaN(num)) return '₹0';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(num);
};

export default function AdminStudentDossierPage() {
  const [applicantId, setApplicantId] = useState('');
  const [dossier, setDossier] = useState<BackendStudentDossierResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadDossier = async (id: string) => {
    const trimmed = id.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const data = await api.getStudentDossier(trimmed);
      setDossier(data);
    } catch (err) {
      setDossier(null);
      setError(err instanceof Error ? err.message : 'Student dossier not found for that Applicant Profile ID.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (
    kind: 'funding' | 'expense' | 'liquidity',
    recordId: string,
    status: BackendVerificationStatus
  ) => {
    setError(null);
    setNotice(null);
    try {
      const note = `Reviewed by officer via CREDORA Student Dossier (${status})`;
      if (kind === 'funding') {
        await api.verifyStudentFunding(recordId, status, note);
      } else if (kind === 'expense') {
        await api.verifyStudentExpense(recordId, status, note);
      } else {
        await api.verifyStudentLiquidity(recordId, status, note);
      }
      setNotice(`${kind.charAt(0).toUpperCase() + kind.slice(1)} record marked ${status}.`);
      if (dossier) {
        await loadDossier(dossier.applicant_profile_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification update failed.');
    }
  };

  return (
    <div className="p-6 md:p-8 max-w-6xl mx-auto space-y-6">
      <div className="space-y-1 border-b border-border pb-5">
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="text-xs font-semibold">
            <ShieldCheck className="size-3.5 mr-1" />
            REVIEWER / ADMIN PORTAL
          </Badge>
          <Badge variant="secondary" className="text-xs">
            <GraduationCap className="size-3.5 mr-1" />
            STUDENT SEGMENT
          </Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Student Dossier & Verification</h1>
        <p className="text-sm text-foreground-secondary">
          Inspect student academic profiles, funding provenance, monthly affordability indicators, and independently verify supporting evidence.
        </p>
      </div>

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadDossier(applicantId);
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <Input
            value={applicantId}
            onChange={(e) => setApplicantId(e.target.value)}
            placeholder="Enter Student Applicant Profile UUID..."
            className="flex-1"
          />
          <Button type="submit" disabled={loading}>
            <Search className="size-4 mr-1.5" />
            {loading ? 'Loading...' : 'Load Student Dossier'}
          </Button>
        </form>
      </Card>

      {error && (
        <div className="p-3.5 rounded-xl border border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-400 text-sm flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 text-sm flex items-center gap-2">
          <CheckCircle2 className="size-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {dossier && (
        <div className="space-y-6">
          <Card className="p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold">{dossier.student_profile.institution_name}</h2>
              <Badge>{dossier.applicant_segment}</Badge>
            </div>
            <p className="text-sm text-foreground-secondary">
              {dossier.student_profile.degree ? `${dossier.student_profile.degree} • ` : ''}
              {dossier.student_profile.course_or_programme}
              {dossier.student_profile.city ? ` • ${dossier.student_profile.city}` : ''}
            </p>
            <p className="text-xs text-foreground-muted">
              Status: {dossier.student_profile.enrolment_status} • Year {dossier.student_profile.academic_year ?? '—'} • Semester {dossier.student_profile.semester ?? '—'}
            </p>
          </Card>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-4">
              <p className="text-xs text-foreground-secondary">Monthly Recurring Support</p>
              <p className="text-xl font-bold">{formatINR(dossier.financial_summary.total_monthly_recurring_support)}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-foreground-secondary">Earned Income / mo</p>
              <p className="text-xl font-bold">{formatINR(dossier.financial_summary.earned_monthly_income)}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-foreground-secondary">Family Support / mo</p>
              <p className="text-xl font-bold">{formatINR(dossier.financial_summary.recurring_family_support)}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-foreground-secondary">Disposable / mo</p>
              <p className="text-xl font-bold">{formatINR(dossier.financial_summary.monthly_disposable_funds)}</p>
            </Card>
          </div>

          <Card className="p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold">Funding & Income Evidence ({dossier.funding_records.length})</h3>
              <div className="flex flex-wrap gap-2">
                {dossier.financial_summary.evidence_sufficiency && (
                  <Badge variant="outline">
                    Sufficiency: {dossier.financial_summary.evidence_sufficiency}
                  </Badge>
                )}
                {(dossier.financial_summary.excluded_rejected_counts?.total ?? 0) > 0 && (
                  <Badge variant="outline" className="text-red-600 border-red-500/40">
                    Excluded Rejected: {dossier.financial_summary.excluded_rejected_counts?.total}
                  </Badge>
                )}
                {(dossier.financial_summary.stale_liquidity_count ?? 0) > 0 && (
                  <Badge variant="outline" className="text-amber-600 border-amber-500/40">
                    Stale Liquidity: {dossier.financial_summary.stale_liquidity_count}
                  </Badge>
                )}
                {(dossier.financial_summary.missing_date_liquidity_count ?? 0) > 0 && (
                  <Badge variant="outline" className="text-amber-600 border-amber-500/40">
                    Undated Liquidity: {dossier.financial_summary.missing_date_liquidity_count}
                  </Badge>
                )}
              </div>
            </div>
            {dossier.financial_summary.category_verification && (
              <div className="flex flex-wrap gap-2 text-xs">
                {Object.entries(dossier.financial_summary.category_verification).map(([cat, info]) => (
                  <Badge key={cat} variant={info.is_verified ? 'default' : 'outline'}>
                    {cat}: {info.is_verified ? 'Verified' : `Unverified (${info.verified_count}/${info.eligible_count})`}
                  </Badge>
                ))}
              </div>
            )}
            <div className="space-y-3">
              {dossier.funding_records.map((rec) => (
                <div
                  key={rec.id}
                  className={`flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl border ${
                    rec.verification_status === 'REJECTED'
                      ? 'border-red-500/40 bg-red-500/5 opacity-80'
                      : 'border-border'
                  }`}
                >
                  <div className="space-y-1">
                    <p className="font-medium text-sm">{rec.provider_or_source}</p>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="secondary">{rec.source_type}</Badge>
                      <Badge variant="outline">{formatINR(rec.amount)} / {rec.frequency}</Badge>
                      <Badge variant="outline">Provenance: {rec.evidence_provenance}</Badge>
                      <Badge variant={rec.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                        {rec.verification_status}
                      </Badge>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button size="sm" variant="outline" onClick={() => handleVerify('funding', rec.id, 'VERIFIED')}>
                      <CheckCircle2 className="size-3.5 mr-1 text-emerald-600" />
                      Verify
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleVerify('funding', rec.id, 'REJECTED')}>
                      <XCircle className="size-3.5 mr-1 text-red-500" />
                      Reject
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card className="p-5 space-y-3">
              <h3 className="font-semibold">Expenses & Obligations ({dossier.expense_records.length})</h3>
              {dossier.expense_records.map((exp) => (
                <div
                  key={exp.id}
                  className={`flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl border ${
                    exp.verification_status === 'REJECTED'
                      ? 'border-red-500/40 bg-red-500/5 opacity-80'
                      : 'border-border/60'
                  }`}
                >
                  <div className="space-y-1">
                    <p className="text-sm font-medium">{exp.description} ({exp.category})</p>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="outline">{formatINR(exp.amount)} / {exp.frequency}</Badge>
                      <Badge variant="outline">{exp.evidence_provenance}</Badge>
                      <Badge variant={exp.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                        {exp.verification_status}
                      </Badge>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button size="sm" variant="outline" onClick={() => handleVerify('expense', exp.id, 'VERIFIED')}>
                      <CheckCircle2 className="size-3.5 text-emerald-600" />
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleVerify('expense', exp.id, 'REJECTED')}>
                      <XCircle className="size-3.5 text-red-500" />
                    </Button>
                  </div>
                </div>
              ))}
            </Card>
            <Card className="p-5 space-y-3">
              <h3 className="font-semibold">Savings & Liquid Reserves ({dossier.liquidity_records.length})</h3>
              {dossier.liquidity_records.map((liq) => (
                <div
                  key={liq.id}
                  className={`flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl border ${
                    liq.verification_status === 'REJECTED'
                      ? 'border-red-500/40 bg-red-500/5 opacity-80'
                      : 'border-border/60'
                  }`}
                >
                  <div className="space-y-1">
                    <p className="text-sm font-medium">{liq.description} ({liq.reserve_type})</p>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="outline">{formatINR(liq.balance)}</Badge>
                      <Badge variant="outline">{liq.evidence_provenance}</Badge>
                      <Badge variant={liq.verification_status === 'VERIFIED' ? 'default' : 'outline'}>
                        {liq.verification_status}
                      </Badge>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button size="sm" variant="outline" onClick={() => handleVerify('liquidity', liq.id, 'VERIFIED')}>
                      <CheckCircle2 className="size-3.5 text-emerald-600" />
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleVerify('liquidity', liq.id, 'REJECTED')}>
                      <XCircle className="size-3.5 text-red-500" />
                    </Button>
                  </div>
                </div>
              ))}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
