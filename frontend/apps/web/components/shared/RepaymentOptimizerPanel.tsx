'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Info,
  Play,
  SlidersHorizontal,
  XCircle,
} from 'lucide-react';
import {
  api,
  ApiError,
  type BackendFeasibilityStatus,
  type BackendFeeTreatment,
  type BackendRepaymentFrequency,
  type BackendRepaymentOptimizationResponse,
  type BackendRepaymentPlanDetail,
  type BackendRepaymentPlanSummary,
} from '@parakh/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

interface RepaymentOptimizerPanelProps {
  applicantProfileId?: string;
  affordabilityAssessmentId?: string | null;
  simulationRunId?: string | null;
  currency?: string;
  isReviewer?: boolean;
}

type SortCriterion = 'rank' | 'stress_headroom' | 'total_interest' | 'installment' | 'tenure' | 'total_repayment';

const STATUS_BADGE: Record<BackendFeasibilityStatus, 'mint' | 'riskHigher' | 'riskModerate'> = {
  FEASIBLE: 'mint',
  INFEASIBLE: 'riskHigher',
  INSUFFICIENT_EVIDENCE: 'riskModerate',
};

export function RepaymentOptimizerPanel({
  applicantProfileId,
  affordabilityAssessmentId,
  simulationRunId,
  currency = 'INR',
  isReviewer = false,
}: RepaymentOptimizerPanelProps) {
  const [runs, setRuns] = useState<BackendRepaymentOptimizationResponse[]>([]);
  const [activeRun, setActiveRun] = useState<BackendRepaymentOptimizationResponse | null>(null);
  const [selectedPlanDetail, setSelectedPlanDetail] = useState<BackendRepaymentPlanDetail | null>(null);
  const [sortBy, setSortBy] = useState<SortCriterion>('rank');
  const [running, setRunning] = useState(false);
  const [loadingSchedule, setLoadingSchedule] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Hypothetical planning simulation inputs (never lender quotes)
  const [principalInput, setPrincipalInput] = useState('25000');
  const [rateInput, setRateInput] = useState('12');
  const [flatFeeInput, setFlatFeeInput] = useState('250');
  const [feeTreatment, setFeeTreatment] = useState<BackendFeeTreatment>('UPFRONT');
  const [tenuresInput, setTenuresInput] = useState('6, 12, 18');
  const [frequencies, setFrequencies] = useState<BackendRepaymentFrequency[]>(['MONTHLY', 'BIWEEKLY']);
  const [startDate, setStartDate] = useState('2027-01-05');

  useEffect(() => {
    let cancelled = false;
    api
      .listRepaymentOptimizations(applicantProfileId)
      .then((data) => {
        if (cancelled) return;
        setRuns(data);
        setActiveRun(data.length > 0 ? data[0] : null);
        setSelectedPlanDetail(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : 'Failed to load repayment optimization runs.');
      });
    return () => {
      cancelled = true;
    };
  }, [applicantProfileId]);

  const toggleFrequency = (freq: BackendRepaymentFrequency) => {
    setFrequencies((prev) => {
      if (prev.includes(freq)) {
        return prev.length > 1 ? prev.filter((f) => f !== freq) : prev;
      }
      return [...prev, freq];
    });
  };

  const handleRunOptimization = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const principals = principalInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const rates = rateInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const tenures = tenuresInput
        .split(',')
        .map((s) => Number(s.trim()))
        .filter((n) => Number.isFinite(n) && n >= 1);

      const res = await api.createRepaymentOptimization({
        applicant_profile_id: applicantProfileId || undefined,
        affordability_assessment_id: affordabilityAssessmentId || undefined,
        simulation_run_id: simulationRunId || undefined,
        currency,
        principals: principals.length ? principals : ['25000'],
        annual_interest_rates_pct: rates.length ? rates : ['12'],
        flat_fee: flatFeeInput || '0',
        percentage_fee_pct: '0',
        fee_treatments: [feeTreatment],
        tenures_months: tenures.length ? tenures : [6, 12, 18],
        frequencies,
        start_dates: [startDate || '2027-01-05'],
      });
      setActiveRun(res);
      setRuns((prev) => [res, ...prev]);
      setSelectedPlanDetail(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to run repayment optimization.');
    } finally {
      setRunning(false);
    }
  };

  const handleInspectSchedule = async (plan: BackendRepaymentPlanSummary) => {
    if (!activeRun) return;
    setLoadingSchedule(true);
    setError(null);
    try {
      const detail = await api.getRepaymentPlanDetail(activeRun.id, plan.id);
      setSelectedPlanDetail(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load repayment schedule.');
    } finally {
      setLoadingSchedule(false);
    }
  };

  const feasiblePlans = useMemo(() => {
    if (!activeRun) return [];
    const list = activeRun.plans.filter((p) => p.feasibility_status === 'FEASIBLE');
    return [...list].sort((a, b) => {
      if (sortBy === 'stress_headroom') {
        return Number(b.stress_headroom ?? 0) - Number(a.stress_headroom ?? 0);
      }
      if (sortBy === 'total_interest') {
        return Number(a.total_interest) - Number(b.total_interest);
      }
      if (sortBy === 'installment') {
        return Number(a.monthly_equivalent_installment) - Number(b.monthly_equivalent_installment);
      }
      if (sortBy === 'tenure') {
        return a.tenure_months - b.tenure_months;
      }
      if (sortBy === 'total_repayment') {
        return Number(a.total_repayment) - Number(b.total_repayment);
      }
      return (a.rank_position ?? 999) - (b.rank_position ?? 999);
    });
  }, [activeRun, sortBy]);

  const nonFeasiblePlans = useMemo(() => {
    if (!activeRun) return [];
    return activeRun.plans.filter((p) => p.feasibility_status !== 'FEASIBLE');
  }, [activeRun]);

  const chartData = useMemo(() => {
    if (!activeRun) return [];
    return activeRun.plans.slice(0, 10).map((p) => ({
      name: `${p.candidate_id} (${p.tenure_months}m ${p.repayment_frequency.slice(0, 1)})`,
      monthlyInstallment: Number(p.monthly_equivalent_installment),
      totalInterest: Number(p.total_interest),
      expectedHeadroom: Number(p.expected_headroom ?? 0),
      stressHeadroom: Number(p.stress_headroom ?? 0),
    }));
  }, [activeRun]);

  return (
    <div className="space-y-4">
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-foreground flex items-center gap-2">
              <SlidersHorizontal className="size-4 text-primary" />
              Adaptive Repayment Schedule Optimizer (Planning Simulation)
            </h3>
            <p className="text-xs text-foreground-muted mt-0.5">
              Evaluates hypothetical repayment configurations against persisted Priority 3 &amp; 4 expected/stress constraints.
              Rates and fees below are simulation assumptions, not lender quotes or loan approvals.
            </p>
          </div>
          {activeRun && (
            <Badge variant={activeRun.outcome_status === 'FEASIBLE_PLANS_FOUND' ? 'mint' : 'riskModerate'}>
              {activeRun.outcome_status.replace(/_/g, ' ')}
            </Badge>
          )}
        </div>

        <form onSubmit={handleRunOptimization} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <label className="space-y-1">
            <span className="text-foreground-muted font-medium">Hypothetical Principal(s) ({currency})</span>
            <input
              type="text"
              value={principalInput}
              onChange={(e) => setPrincipalInput(e.target.value)}
              placeholder="25000, 35000"
              className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-foreground"
            />
          </label>
          <label className="space-y-1">
            <span className="text-foreground-muted font-medium">Assumed Annual Rate(s) (% p.a.)</span>
            <input
              type="text"
              value={rateInput}
              onChange={(e) => setRateInput(e.target.value)}
              placeholder="0, 12, 18"
              className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-foreground"
            />
          </label>
          <label className="space-y-1">
            <span className="text-foreground-muted font-medium">Tenures (months, comma-sep)</span>
            <input
              type="text"
              value={tenuresInput}
              onChange={(e) => setTenuresInput(e.target.value)}
              placeholder="6, 12, 18"
              className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-foreground"
            />
          </label>
          <label className="space-y-1">
            <span className="text-foreground-muted font-medium">Assumed Flat Fee ({currency}) &amp; Mode</span>
            <div className="flex gap-1.5">
              <input
                type="number"
                min="0"
                step="1"
                value={flatFeeInput}
                onChange={(e) => setFlatFeeInput(e.target.value)}
                className="w-1/2 rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
              />
              <select
                value={feeTreatment}
                onChange={(e) => setFeeTreatment(e.target.value as BackendFeeTreatment)}
                className="w-1/2 rounded-md border border-border bg-surface px-2 py-1.5 text-sm text-foreground"
              >
                <option value="UPFRONT">UPFRONT</option>
                <option value="FINANCED">FINANCED</option>
              </select>
            </div>
          </label>
          <div className="space-y-1">
            <span className="text-foreground-muted font-medium block">Repayment Frequencies</span>
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {(['MONTHLY', 'BIWEEKLY', 'WEEKLY'] as BackendRepaymentFrequency[]).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => toggleFrequency(f)}
                  className={`px-2 py-1 rounded border text-xs ${
                    frequencies.includes(f)
                      ? 'bg-primary text-primary-foreground border-primary'
                      : 'bg-surface text-foreground border-border'
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>
          <label className="space-y-1">
            <span className="text-foreground-muted font-medium">Start Date</span>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm text-foreground"
            />
          </label>
          <div className="sm:col-span-2 flex items-end justify-end gap-2">
            <Button type="submit" size="sm" disabled={running}>
              <Play className="size-3.5 mr-1.5" />
              {running ? 'Optimizing...' : isReviewer ? 'Run Reviewer Optimization' : 'Simulate Repayment Plans'}
            </Button>
          </div>
        </form>

        {error && (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive flex items-center gap-2">
            <AlertCircle className="size-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {activeRun && (
          <div className="space-y-4 pt-2 border-t border-border">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-foreground-muted">
              <span>{activeRun.summary}</span>
              <span>
                Policy: <code>{activeRun.policy_version}</code> | Ranking: <code>{activeRun.ranking_policy_version}</code> | Runs: {runs.length}
              </span>
            </div>

            {chartData.length > 0 && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-lg border border-border p-3">
                  <div className="text-xs font-medium text-foreground mb-2">
                    Monthly-Equivalent Installment vs Total Interest ({activeRun.currency})
                  </div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--popover)',
                            borderColor: 'var(--border)',
                            borderRadius: '8px',
                            color: 'var(--popover-foreground)',
                            fontSize: '12px',
                          }}
                          itemStyle={{ color: 'var(--popover-foreground)' }}
                          labelStyle={{ color: 'var(--popover-foreground)', fontWeight: 600 }}
                          cursor={{ fill: 'var(--accent)', opacity: 0.25 }}
                        />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Bar dataKey="monthlyInstallment" name="Monthly Equiv. Installment" fill="#2563eb" />
                        <Bar dataKey="totalInterest" name="Total Interest" fill="#f59e0b" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
                <div className="rounded-lg border border-border p-3">
                  <div className="text-xs font-medium text-foreground mb-2">
                    Expected vs Stress Scenario Headroom ({activeRun.currency}/month)
                  </div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--popover)',
                            borderColor: 'var(--border)',
                            borderRadius: '8px',
                            color: 'var(--popover-foreground)',
                            fontSize: '12px',
                          }}
                          itemStyle={{ color: 'var(--popover-foreground)' }}
                          labelStyle={{ color: 'var(--popover-foreground)', fontWeight: 600 }}
                          cursor={{ fill: 'var(--accent)', opacity: 0.25 }}
                        />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Bar dataKey="expectedHeadroom" name="Expected Headroom" fill="#10b981" />
                        <Bar dataKey="stressHeadroom" name="Stress Headroom" fill="#ef4444" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            )}

            {/* Feasible Plans Section */}
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-foreground flex items-center gap-1.5">
                  <CheckCircle2 className="size-4 text-emerald-500" />
                  Feasible Simulated Plans ({feasiblePlans.length})
                </h4>
                <label className="text-xs flex items-center gap-1.5 text-foreground-muted">
                  <span>Sort by:</span>
                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value as SortCriterion)}
                    className="rounded border border-border bg-surface px-2 py-1 text-xs text-foreground"
                  >
                    <option value="rank">Default Multi-Criteria Order</option>
                    <option value="stress_headroom">Highest Stress Headroom</option>
                    <option value="total_interest">Lowest Total Interest</option>
                    <option value="installment">Lowest Monthly Installment</option>
                    <option value="tenure">Shortest Tenure</option>
                    <option value="total_repayment">Lowest Total Repayment</option>
                  </select>
                </label>
              </div>

              {feasiblePlans.length === 0 ? (
                <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-foreground">
                  No candidate plan satisfied all expected, stress, and liquidity safeguards. Thresholds were not relaxed.
                </div>
              ) : (
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-surface-muted text-foreground-muted uppercase">
                      <tr>
                        <th className="p-2.5">Rank</th>
                        <th className="p-2.5">Plan</th>
                        <th className="p-2.5">Principal / Rate</th>
                        <th className="p-2.5">Installment</th>
                        <th className="p-2.5">Total Interest / Repayment</th>
                        <th className="p-2.5">Stress Headroom</th>
                        <th className="p-2.5">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {feasiblePlans.map((p) => (
                        <tr key={p.id} className="hover:bg-surface-muted/40">
                          <td className="p-2.5 font-semibold">#{p.rank_position}</td>
                          <td className="p-2.5">
                            <div className="font-medium text-foreground">{p.candidate_id}</div>
                            <div className="text-foreground-muted">
                              {p.tenure_months}m · {p.repayment_frequency} ({p.tenure_periods} periods)
                            </div>
                          </td>
                          <td className="p-2.5">
                            <div>{p.principal} {activeRun.currency}</div>
                            <div className="text-foreground-muted">{p.annual_interest_rate_pct}% p.a. ({p.fee_treatment})</div>
                          </td>
                          <td className="p-2.5">
                            <div className="font-medium">{p.periodic_installment} {activeRun.currency}</div>
                            <div className="text-foreground-muted">~{p.monthly_equivalent_installment}/mo</div>
                          </td>
                          <td className="p-2.5">
                            <div>Int: {p.total_interest} | Fees: {p.total_fees}</div>
                            <div className="text-foreground-muted">Total: {p.total_repayment}</div>
                          </td>
                          <td className="p-2.5">
                            <Badge variant="mint">{p.stress_headroom ?? '0.00'} /mo</Badge>
                          </td>
                          <td className="p-2.5">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleInspectSchedule(p)}
                              disabled={loadingSchedule}
                            >
                              <Calendar className="size-3.5 mr-1" />
                              Schedule
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Infeasible & Insufficient Evidence Plans */}
            {nonFeasiblePlans.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-foreground flex items-center gap-1.5">
                  <XCircle className="size-4 text-destructive" />
                  Rejected / Insufficient-Evidence Alternatives ({nonFeasiblePlans.length})
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {nonFeasiblePlans.map((p) => (
                    <div key={p.id} className="rounded-md border border-border p-3 text-xs space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-foreground">
                          {p.candidate_id} — {p.tenure_months}m {p.repayment_frequency} ({p.periodic_installment} {activeRun.currency})
                        </span>
                        <Badge variant={STATUS_BADGE[p.feasibility_status]}>{p.feasibility_status}</Badge>
                      </div>
                      <p className="text-foreground-muted">{p.explanation}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Selected Amortization Schedule Detail */}
            {selectedPlanDetail && (
              <div className="rounded-lg border border-primary/30 bg-surface p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-foreground">
                    Installment Schedule — {selectedPlanDetail.candidate_id} ({selectedPlanDetail.repayment_frequency}, {selectedPlanDetail.tenure_periods} periods)
                  </h4>
                  <Button size="sm" variant="outline" onClick={() => setSelectedPlanDetail(null)}>
                    Close Schedule
                  </Button>
                </div>
                <div className="overflow-x-auto max-h-72 border border-border rounded">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-surface-muted text-foreground-muted sticky top-0">
                      <tr>
                        <th className="p-2">#</th>
                        <th className="p-2">Date</th>
                        <th className="p-2">Opening</th>
                        <th className="p-2">Fees</th>
                        <th className="p-2">Installment</th>
                        <th className="p-2">Principal</th>
                        <th className="p-2">Interest</th>
                        <th className="p-2">Closing</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {selectedPlanDetail.schedule_entries.map((row) => (
                        <tr key={row.installment_number}>
                          <td className="p-2">{row.installment_number}</td>
                          <td className="p-2">{row.repayment_date}</td>
                          <td className="p-2">{row.opening_principal}</td>
                          <td className="p-2">{row.fees_due}</td>
                          <td className="p-2 font-medium">{row.installment_amount}</td>
                          <td className="p-2">{row.principal_repaid}</td>
                          <td className="p-2">{row.interest_paid}</td>
                          <td className="p-2">{row.closing_principal}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="rounded-md bg-surface-muted/60 p-2.5 text-[11px] text-foreground-muted flex items-start gap-2">
              <Info className="size-3.5 mt-0.5 shrink-0" />
              <span>
                Planning Disclaimer: All ranked schedules are deterministic simulations under configured assumptions.
                They do not represent loan offers, interest-rate quotes, underwriting decisions, or credit approvals.
              </span>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
