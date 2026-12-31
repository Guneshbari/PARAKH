'use client';

import React, { useState } from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import { Activity, Play, AlertTriangle, Info } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type {
  BackendProjectionGranularity,
  BackendSimulationHorizon,
  BackendSimulationRequest,
  BackendSimulationRunResponse,
} from '@parakh/api';

interface ScenarioComparisonPanelProps {
  runs: BackendSimulationRunResponse[];
  activeRun: BackendSimulationRunResponse | null;
  onSelectRun: (run: BackendSimulationRunResponse) => void;
  onRunSimulation: (req: BackendSimulationRequest) => Promise<void>;
  isRunning: boolean;
}

export function ScenarioComparisonPanel({
  runs,
  activeRun,
  onSelectRun,
  onRunSimulation,
  isRunning,
}: ScenarioComparisonPanelProps) {
  const [horizon, setHorizon] = useState<BackendSimulationHorizon>('3_MONTHS');
  const [granularity, setGranularity] = useState<BackendProjectionGranularity>('MONTHLY');

  const payload = activeRun?.result_payload;
  const scenarios = payload?.scenarios;
  const fixedBaseline = payload?.fixed_monthly_income_baseline;

  const chartData = React.useMemo(() => {
    if (!scenarios || !fixedBaseline) return [];
    const basePeriods =
      granularity === 'WEEKLY'
        ? scenarios.EXPECTED.weekly_periods
        : scenarios.EXPECTED.monthly_periods;
    const perPeriodFixed =
      granularity === 'WEEKLY'
        ? Number(fixedBaseline.horizon_total) / Math.max(1, scenarios.EXPECTED.weekly_periods.length)
        : Number(fixedBaseline.monthly_amount);

    return basePeriods.map((p, idx) => ({
      period: p.period_label,
      OPTIMISTIC: Number(
        (granularity === 'WEEKLY'
          ? scenarios.OPTIMISTIC.weekly_periods[idx]
          : scenarios.OPTIMISTIC.monthly_periods[idx]
        )?.projected_earned ?? 0
      ),
      EXPECTED: Number(p.projected_earned),
      STRESS: Number(
        (granularity === 'WEEKLY'
          ? scenarios.STRESS.weekly_periods[idx]
          : scenarios.STRESS.monthly_periods[idx]
        )?.projected_earned ?? 0
      ),
      FIXED_BASELINE: Number(perPeriodFixed.toFixed(2)),
    }));
  }, [scenarios, fixedBaseline, granularity]);

  return (
    <Card className="p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-foreground flex items-center gap-2">
            <Activity className="size-5 text-primary" />
            CREDORA Income Scenario Simulation (Projected)
          </h2>
          <p className="text-xs text-foreground-muted">
            Simulated projections only — NOT guaranteed earnings or a loan approval decision.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Simulation Horizon"
            value={horizon}
            onChange={(e) => setHorizon(e.target.value as BackendSimulationHorizon)}
            className="h-8 rounded-md border border-border bg-background px-2.5 text-xs text-foreground"
          >
            <option value="1_MONTH">1 Month</option>
            <option value="3_MONTHS">3 Months</option>
            <option value="6_MONTHS">6 Months</option>
          </select>
          <select
            aria-label="Projection Granularity"
            value={granularity}
            onChange={(e) => setGranularity(e.target.value as BackendProjectionGranularity)}
            className="h-8 rounded-md border border-border bg-background px-2.5 text-xs text-foreground"
          >
            <option value="MONTHLY">Monthly</option>
            <option value="WEEKLY">Weekly</option>
          </select>
          <Button
            size="sm"
            className="h-8"
            disabled={isRunning}
            onClick={() => onRunSimulation({ horizon, granularity, seed: 42 })}
          >
            <Play className="size-3.5 mr-1.5" />
            {isRunning ? 'Simulating...' : 'Run Simulation'}
          </Button>
        </div>
      </div>

      {runs.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-foreground-muted">Saved Runs:</span>
          {runs.slice(0, 5).map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => onSelectRun(r)}
              className={`px-2 py-1 rounded border text-xs ${
                activeRun?.id === r.id
                  ? 'border-primary text-primary font-medium'
                  : 'border-border text-foreground-muted'
              }`}
            >
              {r.horizon} · {new Date(r.created_at).toLocaleDateString()}
            </button>
          ))}
        </div>
      )}

      {!activeRun || !payload || !scenarios || !fixedBaseline ? (
        <p className="text-sm text-foreground-muted py-6 text-center">
          Click &ldquo;Run Simulation&rdquo; to project Optimistic, Expected, Stress, and Fixed-Monthly Baseline income.
        </p>
      ) : (
        <div className="space-y-5">
          {/* Sufficiency & Confidence */}
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">Sufficiency: {activeRun.data_sufficiency}</Badge>
            <Badge variant="outline">Confidence: {activeRun.confidence_label}</Badge>
            <Badge variant="outline">Engine: {activeRun.engine_version}</Badge>
            <Badge variant="outline">Seed: {activeRun.seed}</Badge>
          </div>

          {activeRun.data_sufficiency === 'INSUFFICIENT_DATA' && (
            <div className="p-3 rounded-md border border-amber-500/30 bg-amber-500/5 text-xs text-amber-700 dark:text-amber-300 flex items-center gap-2">
              <AlertTriangle className="size-4 shrink-0" />
              <span>
                Insufficient historical income records; simulated projections carry LOW confidence.
              </span>
            </div>
          )}

          {/* 4-Card Scenario vs Fixed Baseline Comparison */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {(['OPTIMISTIC', 'EXPECTED', 'STRESS'] as const).map((stype) => {
              const s = scenarios[stype];
              const cmp = fixedBaseline.comparisons_vs_scenarios[stype];
              return (
                <Card key={stype} className="p-3.5 space-y-1">
                  <p className="text-xs font-semibold text-foreground-muted">{stype} (Simulated)</p>
                  <p className="text-xl font-bold text-foreground">
                    {activeRun.currency} {Number(s.total_projected_earned).toLocaleString()}
                  </p>
                  <p className="text-xs text-foreground-muted">
                    Cash receipts: {activeRun.currency} {Number(s.total_projected_cash_receipts).toLocaleString()}
                  </p>
                  {cmp?.percentage_difference && (
                    <p className="text-xs text-foreground-muted">
                      vs Fixed Baseline: {Number(cmp.percentage_difference) >= 0 ? '+' : ''}
                      {cmp.percentage_difference}%
                    </p>
                  )}
                </Card>
              );
            })}
            <Card className="p-3.5 space-y-1 border-dashed">
              <p className="text-xs font-semibold text-foreground-muted">FIXED MONTHLY BASELINE</p>
              <p className="text-xl font-bold text-foreground">
                {activeRun.currency} {Number(fixedBaseline.horizon_total).toLocaleString()}
              </p>
              <p className="text-xs text-foreground-muted">
                {activeRun.currency} {Number(fixedBaseline.monthly_amount).toLocaleString()} / month
              </p>
              <p className="text-[11px] text-foreground-muted">Comparison reference only</p>
            </Card>
          </div>

          {/* Chart */}
          <div className="h-64 w-full min-w-0" role="region" aria-label="Income Scenario Comparison Chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="period" fontSize={11} />
                <YAxis fontSize={11} />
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
                />
                <Legend />
                <Line type="monotone" dataKey="OPTIMISTIC" stroke="#10B981" strokeWidth={2} />
                <Line type="monotone" dataKey="EXPECTED" stroke="#472393" strokeWidth={2} />
                <Line type="monotone" dataKey="STRESS" stroke="#EF4444" strokeWidth={2} />
                <Line type="monotone" dataKey="FIXED_BASELINE" stroke="#64748B" strokeDasharray="5 5" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Explanations */}
          <div className="space-y-2 text-xs text-foreground-muted">
            {(['OPTIMISTIC', 'EXPECTED', 'STRESS'] as const).map((stype) => (
              <p key={stype}>
                <span className="font-semibold text-foreground">{stype}:</span>{' '}
                {scenarios[stype].explanation}
              </p>
            ))}
            <p className="flex items-center gap-1.5 pt-1">
              <Info className="size-3.5 shrink-0" />
              <span>{payload.limitations[0]}</span>
            </p>
          </div>
        </div>
      )}
    </Card>
  );
}
