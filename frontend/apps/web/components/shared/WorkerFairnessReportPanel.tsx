'use client';

import React, { useEffect, useState } from 'react';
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
import { AlertTriangle, BarChart3, Play, Scale } from 'lucide-react';
import {
  api,
  ApiError,
  type BackendFairnessEvaluationResponse,
} from '@parakh/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

export function WorkerFairnessReportPanel() {
  const [evaluations, setEvaluations] = useState<BackendFairnessEvaluationResponse[]>([]);
  const [active, setActive] = useState<BackendFairnessEvaluationResponse | null>(null);
  const [origin, setOrigin] = useState<'SYNTHETIC_BENCHMARK' | 'REAL_PRODUCTION'>('SYNTHETIC_BENCHMARK');
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listFairnessEvaluations()
      .then((list) => {
        if (cancelled) return;
        setEvaluations(list);
        if (list.length > 0) setActive(list[0]);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Failed to load fairness evaluations.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const created = await api.createFairnessEvaluation({
        dataset_origin: origin,
        min_sample_size: 5,
      });
      setActive(created);
      setEvaluations((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to execute fairness evaluation.');
    } finally {
      setRunning(false);
    }
  };

  const chartData = (active?.cohorts_payload ?? []).map((c) => ({
    category: c.worker_category.replace(/_/g, ' '),
    stressAffordablePct:
      c.metrics.stress_affordable_rate_among_eligible.rate !== null &&
      c.metrics.stress_affordable_rate_among_eligible.rate !== undefined
        ? Math.round(c.metrics.stress_affordable_rate_among_eligible.rate * 100)
        : 0,
    insufficientPct:
      c.metrics.insufficient_evidence_rate.rate !== null &&
      c.metrics.insufficient_evidence_rate.rate !== undefined
        ? Math.round(c.metrics.insufficient_evidence_rate.rate * 100)
        : 0,
  }));

  return (
    <Card className="p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-foreground flex items-center gap-2">
            <Scale className="size-4 text-primary" />
            Worker-Type Fairness Evaluation (Read-Only Descriptive Report)
          </h3>
          <p className="text-xs text-foreground-muted mt-0.5">
            Compares assessment, affordability, insufficient-evidence, and repayment metrics across worker cohorts with 95% Wilson &amp; bootstrap CIs.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={origin}
            onChange={(e) => setOrigin(e.target.value as 'SYNTHETIC_BENCHMARK' | 'REAL_PRODUCTION')}
            className="rounded border border-border bg-surface px-2.5 py-1.5 text-xs text-foreground"
          >
            <option value="SYNTHETIC_BENCHMARK">SYNTHETIC_BENCHMARK</option>
            <option value="REAL_PRODUCTION">REAL_PRODUCTION</option>
          </select>
          <Button size="sm" onClick={handleRun} disabled={running}>
            <Play className="size-3.5 mr-1.5" />
            {running ? 'Evaluating...' : 'Run Fairness Evaluation'}
          </Button>
        </div>
      </div>

      {error && <p className="text-xs text-destructive">{error}</p>}

      {active && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Badge variant={active.dataset_origin === 'SYNTHETIC_BENCHMARK' ? 'riskModerate' : 'secondary'}>
              {active.dataset_origin}
            </Badge>
            <span className="text-foreground-muted">
              Total Samples: <strong>{active.total_samples}</strong> | Min Sample Size: {active.min_sample_size} | Version:{' '}
              <code>{active.fairness_evaluation_version}</code> | History Runs: {evaluations.length}
            </span>
          </div>

          {chartData.length > 0 && (
            <div className="rounded-lg border border-border p-3">
              <div className="text-xs font-medium text-foreground mb-2 flex items-center gap-1.5">
                <BarChart3 className="size-3.5 text-primary" />
                Stress-Affordable Rate (Eligible) vs Insufficient-Evidence Rate (%)
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: 16, bottom: 28 }}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis
                      dataKey="category"
                      interval={0}
                      tick={{ fontSize: 11, fill: 'var(--foreground-muted)' }}
                      angle={-25}
                      textAnchor="end"
                      height={64}
                    />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: 'var(--foreground-muted)' }} />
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
                    <Bar dataKey="stressAffordablePct" name="Stress Affordable (%)" fill="#10b981" />
                    <Bar dataKey="insufficientPct" name="Insufficient Evidence (%)" fill="#f59e0b" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full text-xs text-left">
              <thead className="bg-surface-muted text-foreground-muted uppercase">
                <tr>
                  <th className="px-3 py-2.5 whitespace-nowrap">Worker Category</th>
                  <th className="px-3 py-2.5 whitespace-nowrap">Samples (Eligible)</th>
                  <th className="px-3 py-2.5 whitespace-nowrap">Insufficient Rate (95% CI)</th>
                  <th className="px-3 py-2.5 whitespace-nowrap">Stress Affordable (95% CI)</th>
                  <th className="px-3 py-2.5 whitespace-nowrap">Mean Max Stress EMI (CI)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {active.cohorts_payload.map((c) => (
                  <tr key={c.worker_category}>
                    <td className="p-2.5 font-medium text-foreground">
                      <div>{c.worker_category}</div>
                      {c.is_small_sample && (
                        <Badge variant="riskModerate" className="mt-1">SMALL_SAMPLE</Badge>
                      )}
                    </td>
                    <td className="p-2.5">
                      {c.sample_count} ({c.eligible_count} eligible)
                    </td>
                    <td className="p-2.5">
                      {c.metrics.insufficient_evidence_rate.is_small_sample
                        ? `Withheld (${c.metrics.insufficient_evidence_rate.numerator}/${c.metrics.insufficient_evidence_rate.denominator})`
                        : `${Math.round((c.metrics.insufficient_evidence_rate.rate ?? 0) * 100)}% [${c.metrics.insufficient_evidence_rate.ci_lower}, ${c.metrics.insufficient_evidence_rate.ci_upper}]`}
                    </td>
                    <td className="p-2.5">
                      {c.metrics.stress_affordable_rate_among_eligible.is_small_sample
                        ? `Withheld (${c.metrics.stress_affordable_rate_among_eligible.numerator}/${c.metrics.stress_affordable_rate_among_eligible.denominator})`
                        : `${Math.round((c.metrics.stress_affordable_rate_among_eligible.rate ?? 0) * 100)}% [${c.metrics.stress_affordable_rate_among_eligible.ci_lower}, ${c.metrics.stress_affordable_rate_among_eligible.ci_upper}]`}
                    </td>
                    <td className="p-2.5">
                      {c.metrics.max_sustainable_emi_stress_ci.is_small_sample
                        ? 'Withheld (small sample)'
                        : `${c.metrics.max_sustainable_emi_stress_ci.mean} [${c.metrics.max_sustainable_emi_stress_ci.ci_lower}, ${c.metrics.max_sustainable_emi_stress_ci.ci_upper}]`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-[11px] text-foreground space-y-1">
            <div className="font-semibold flex items-center gap-1.5">
              <AlertTriangle className="size-3.5 text-amber-500" />
              Statistical Limitations &amp; Governance Disclaimer
            </div>
            <p>{active.governance_disclaimer}</p>
            <ul className="list-disc pl-4 text-foreground-muted">
              {active.limitations.map((lim, idx) => (
                <li key={idx}>{lim}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </Card>
  );
}
