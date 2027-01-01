'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  GraduationCap,
  Search,
  CheckCircle2,
  XCircle,
  AlertCircle,
  ShieldCheck,
  RefreshCw,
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
  const [allDossiers, setAllDossiers] = useState<BackendStudentDossierResponse[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [dossier, setDossier] = useState<BackendStudentDossierResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAllDossiers = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const apps = await api.getApplications();
      const uniqueProfileIds = Array.from(
        new Set(apps.map((a) => a.applicant_profile_id).filter(Boolean))
      );
      const results = await Promise.all(
        uniqueProfileIds.map(async (pid) => {
          try {
            return await api.getStudentDossier(pid);
          } catch {
            return null;
          }
        })
      );
      const loaded = results.filter((d): d is BackendStudentDossierResponse => d !== null);
      setAllDossiers(loaded);
      setDossier((prev) => {
        if (prev) {
          return loaded.find((d) => d.applicant_profile_id === prev.applicant_profile_id) || loaded[0] || null;
        }
        return loaded[0] || null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load student dossiers.');
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const run = async () => {
      if (active) await loadAllDossiers();
    };
    void run();
    return () => {
      active = false;
    };
  }, [loadAllDossiers]);

  const loadDossier = async (id: string) => {
    const trimmed = id.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const data = await api.getStudentDossier(trimmed);
      setDossier(data);
      setAllDossiers((prev) =>
        prev.some((d) => d.applicant_profile_id === data.applicant_profile_id)
          ? prev.map((d) => (d.applicant_profile_id === data.applicant_profile_id ? data : d))
          : [data, ...prev]
      );
    } catch (err) {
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

  const filteredDossiers = allDossiers.filter((d) => {
    const q = applicantId.trim().toLowerCase();
    if (!q) return true;
    return (
      d.applicant_profile_id.toLowerCase().includes(q) ||
      d.student_profile.institution_name.toLowerCase().includes(q) ||
      d.student_profile.course_or_programme.toLowerCase().includes(q) ||
      (d.student_profile.city || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="p-6 md:p-8 max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-5">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-xs font-semibold">
              <ShieldCheck className="size-3.5 mr-1" />
              REVIEWER / ADMIN PORTAL
            </Badge>
            <Badge variant="secondary" className="text-xs">
              <GraduationCap className="size-3.5 mr-1" />
              {allDossiers.length} STUDENT DOSSIER{allDossiers.length === 1 ? '' : 'S'}
            </Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Student Dossier & Verification</h1>
          <p className="text-sm text-foreground-secondary">
            Browse all student academic profiles, funding provenance, monthly affordability indicators, and independently verify supporting evidence.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void loadAllDossiers()} disabled={loadingList}>
          <RefreshCw className={`size-4 mr-1.5 ${loadingList ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {/* Filter / Lookup Bar */}
      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (applicantId.trim().length > 20) void loadDossier(applicantId);
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <Input
            value={applicantId}
            onChange={(e) => setApplicantId(e.target.value)}
            placeholder="Filter by institution, programme, city, or paste Applicant Profile UUID..."
            className="flex-1"
          />
          <Button type="submit" disabled={loading}>
            <Search className="size-4 mr-1.5" />
            {loading ? 'Loading...' : 'Lookup UUID'}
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

      {/* Preloaded Student Dossiers Grid */}
      <div className="space-y-2.5">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-foreground-secondary">
          All Student Dossiers ({filteredDossiers.length})
        </h2>
        {loadingList ? (
          <Card className="p-6 text-sm text-foreground-secondary">Loading all student dossiers...</Card>
        ) : filteredDossiers.length === 0 ? (
          <Card className="p-6 text-sm text-foreground-secondary">No student dossiers match your filter.</Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {filteredDossiers.map((item) => {
              const selected = dossier?.applicant_profile_id === item.applicant_profile_id;
              return (
                <button
                  key={item.applicant_profile_id}
                  type="button"
                  onClick={() => setDossier(item)}
                  className={`text-left p-4 rounded-2xl border transition-all cursor-pointer ${
                    selected
                      ? 'border-[#472393] bg-[#F5F1FF]/60 dark:border-foreground dark:bg-surface-elevated shadow-sm'
                      : 'border-border bg-surface hover:bg-surface-highlight/50'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-0.5">
                      <p className="font-semibold text-sm text-foreground">
                        {item.student_profile.institution_name}
                      </p>
                      <p className="text-xs text-foreground-secondary">
                        {item.student_profile.degree ? `${item.student_profile.degree} • ` : ''}
                        {item.student_profile.course_or_programme}
                        {item.student_profile.city ? ` • ${item.student_profile.city}` : ''}
                      </p>
                    </div>
                    <Badge variant={item.financial_summary.evidence_sufficiency === 'SUFFICIENT_EVIDENCE' ? 'default' : 'outline'}>
                      {item.financial_summary.evidence_sufficiency || 'LIMITED_EVIDENCE'}
                    </Badge>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 mt-3 text-xs text-foreground-secondary font-mono">
                    <span>Support: {formatINR(item.financial_summary.total_monthly_recurring_support)}/mo</span>
                    <span>Disposable: {formatINR(item.financial_summary.monthly_disposable_funds)}/mo</span>
                    <span>Savings: {formatINR(item.financial_summary.total_liquid_reserves)}</span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Selected Dossier Detail */}
      {dossier && (
        <div className="space-y-6 pt-2 border-t border-border">
          <Card className="p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold">{dossier.student_profile.institution_name}</h2>
              <div className="flex items-center gap-2">
                <Badge variant="outline" className="font-mono text-xs">
                  {dossier.applicant_profile_id.slice(0, 8)}
                </Badge>
                <Badge>{dossier.applicant_segment}</Badge>
              </div>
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
                      <XCircle className="size-3.5 mr-1 text-destructive" />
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
                      <XCircle className="size-3.5 text-destructive" />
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
                      <XCircle className="size-3.5 text-destructive" />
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
