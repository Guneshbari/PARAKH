'use client';

import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { AlertTriangle, Layers, ShieldCheck, Clock, RefreshCw } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import type { BackendIncomeSummaryResponse } from '@parakh/api';

interface IncomeSourceTimelineProps {
  summary: BackendIncomeSummaryResponse;
}

const formatMoney = (val: string | number, currency = 'INR') => {
  const num = Number(val ?? 0);
  if (currency === 'INR') {
    return `₹${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
  return `${currency} ${num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

export function IncomeSourceTimeline({ summary }: IncomeSourceTimelineProps) {
  const p = summary.primary_summary;
  const currency = summary.primary_currency || 'INR';

  const weeklyChartData = (p.weekly_totals || []).map((w) => ({
    week: w.week_start,
    netSettled: Number(w.net_settled),
    pending: Number(w.pending_amount),
    delayed: Number(w.delayed_amount),
  }));

  return (
    <div className="space-y-6">
      {/* Top KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4 space-y-1">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Net Settled Income
          </p>
          <p className="text-2xl font-bold text-foreground">
            {formatMoney(p.net_settled_income, currency)}
          </p>
          <p className="text-xs text-foreground-muted">
            Gross {formatMoney(p.total_settled_gross, currency)} · Reversals{' '}
            {formatMoney(p.total_reversals_and_refunds, currency)}
          </p>
        </Card>

        <Card className="p-4 space-y-1">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Pending &amp; Delayed
          </p>
          <p className="text-2xl font-bold text-foreground">
            {formatMoney(
              Number(p.pending_payout_amount) + Number(p.delayed_payout_amount),
              currency
            )}
          </p>
          <p className="text-xs text-foreground-muted">
            Excluded from settled cashflow
          </p>
        </Card>

        <Card className="p-4 space-y-1">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Recurrence Pattern
          </p>
          <div className="flex items-center gap-2 pt-0.5">
            <Badge variant="outline">{summary.recurrence_classification}</Badge>
            {summary.recurrence_confidence && (
              <span className="text-xs text-foreground-muted">
                Conf. {Math.round(Number(summary.recurrence_confidence) * 100)}%
              </span>
            )}
          </div>
          <p className="text-xs text-foreground-muted leading-relaxed">
            {summary.recurrence_rationale}
          </p>
        </Card>

        <Card className="p-4 space-y-1">
          <p className="text-xs font-medium text-foreground-muted uppercase tracking-wider">
            Source Concentration
          </p>
          <p className="text-2xl font-bold text-foreground">
            {p.largest_source_contribution_pct}%
          </p>
          <p className="text-xs text-foreground-muted">
            {summary.distinct_active_source_count} active ·{' '}
            {p.single_source_dependency_flag ? 'Single-source dependency' : 'Diversified'}
          </p>
        </Card>
      </div>

      {/* Weekly Consolidated Timeline Chart */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-foreground flex items-center gap-2">
              <Layers className="size-4 opacity-80" />
              Consolidated Weekly Income Timeline ({summary.business_timezone})
            </h3>
            <p className="text-xs text-foreground-muted">{p.income_basis}</p>
          </div>
          <Badge variant="outline" className="text-xs">
            {p.income_event_count} events · {summary.observation_days}d window
          </Badge>
        </div>

        {weeklyChartData.length > 0 ? (
          <div className="h-64 w-full min-w-0" role="region" aria-label="Weekly Income Timeline Chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyChartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="week" fontSize={11} tickLine={false} />
                <YAxis fontSize={11} tickLine={false} />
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
                <Bar dataKey="netSettled" name="Net Settled" fill="#472393" radius={[4, 4, 0, 0]} />
                <Bar dataKey="pending" name="Pending" fill="#94A3B8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="text-sm text-foreground-muted py-8 text-center">
            No income events recorded in this observation window.
          </p>
        )}
      </Card>

      {/* Source Breakdown */}
      <Card className="p-5 space-y-3">
        <h3 className="text-base font-semibold text-foreground">Source Contribution Breakdown</h3>
        {p.source_breakdown.length === 0 ? (
          <p className="text-sm text-foreground-muted">No income sources registered yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-border text-xs text-foreground-muted uppercase">
                  <th className="py-2 pr-3">Source</th>
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Net Settled</th>
                  <th className="py-2 pr-3">Share</th>
                  <th className="py-2 pr-3">Pattern</th>
                  <th className="py-2">Verification &amp; Provenance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50">
                {p.source_breakdown.map((src) => (
                  <tr key={src.source_id}>
                    <td className="py-2.5 pr-3 font-medium text-foreground">{src.display_name}</td>
                    <td className="py-2.5 pr-3 text-xs text-foreground-muted">{src.category}</td>
                    <td className="py-2.5 pr-3 font-medium">
                      {formatMoney(src.net_settled, currency)}
                    </td>
                    <td className="py-2.5 pr-3">{src.contribution_percentage}%</td>
                    <td className="py-2.5 pr-3">
                      <Badge variant="outline" className="text-xs">
                        {src.recurrence_classification}
                      </Badge>
                    </td>
                    <td className="py-2.5 text-xs text-foreground-muted">
                      <span className="inline-flex items-center gap-1">
                        {src.verification_status === 'VERIFIED' ? (
                          <ShieldCheck className="size-3.5 text-emerald-500" />
                        ) : (
                          <Clock className="size-3.5 text-amber-500" />
                        )}
                        {src.verification_status} · {src.provenance}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Data Quality & Missing Period Warnings */}
      {p.data_quality_warnings && p.data_quality_warnings.length > 0 && (
        <Card className="p-4 border-amber-500/30 bg-amber-500/5 space-y-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-600 dark:text-amber-400">
            <AlertTriangle className="size-4" />
            <span>Data Quality &amp; Observation Notices (Non-Adverse)</span>
          </div>
          <ul className="space-y-1 text-xs text-foreground-muted list-disc pl-5">
            {p.data_quality_warnings.map((w, idx) => (
              <li key={`${w.code}-${idx}`}>
                <span className="font-medium text-foreground">{w.code}:</span> {w.message}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {summary.currency_limitation && (
        <Card className="p-3 text-xs text-foreground-muted flex items-center gap-2">
          <RefreshCw className="size-3.5 shrink-0" />
          <span>{summary.currency_limitation}</span>
        </Card>
      )}
    </div>
  );
}
