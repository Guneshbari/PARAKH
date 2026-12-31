'use client';

import React, { useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import {
  Download,
  FileText,
  Info,
  CheckCircle2,
  AlertTriangle,
  X,
} from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { BackendFlexiCreditComparisonResponse } from '@parakh/api';

interface FlexiCreditComparisonDashboardProps {
  comparison: BackendFlexiCreditComparisonResponse;
  onDownloadPdf?: (assessmentId: string) => Promise<void>;
  isDownloadingPdf?: boolean;
}

export function FlexiCreditComparisonDashboard({
  comparison,
  onDownloadPdf,
  isDownloadingPdf = false,
}: FlexiCreditComparisonDashboardProps) {
  const [timelineGranularity, setTimelineGranularity] = useState<'WEEKLY' | 'MONTHLY'>('WEEKLY');
  const [showReportModal, setShowReportModal] = useState(false);

  const cmp = comparison.fixed_vs_variable_comparison;
  const ids = comparison.source_identifiers;
  const cur = comparison.currency || 'INR';
  const inc = comparison.income_profile_summary;
  const expl = comparison.explainability;

  // Chart 1: Historical Income Timeline
  const timelineData =
    timelineGranularity === 'WEEKLY'
      ? (inc.weekly_totals || []).map((w) => ({
          period: w.week_start,
          netSettled: Number(w.net_settled),
          pending: Number(w.pending_amount),
        }))
      : (inc.monthly_totals || []).map((m) => ({
          period: m.month,
          netSettled: Number(m.net_settled),
          pending: Number(m.pending_amount),
        }));

  // Chart 2: Source Breakdown
  const sourceData = (inc.source_breakdown || []).map((s) => ({
    name: s.display_name,
    netSettled: Number(s.net_settled),
    share: Number(s.contribution_percentage),
  }));

  // Chart 3: Fixed Baseline vs Variable 3-Scenario Comparison
  const scenarioComparisonData = [
    { name: 'Fixed Baseline', amount: Number(cmp.fixed_baseline_monthly ?? 0) },
    { name: 'Optimistic', amount: Number(cmp.optimistic_monthly_income ?? 0) },
    { name: 'Expected', amount: Number(cmp.expected_monthly_income ?? 0) },
    { name: 'Stress', amount: Number(cmp.stress_monthly_income ?? 0) },
  ];

  // Chart 4: Residual Income vs EMI Capacity
  const capacityData = [
    { name: 'Expected Residual', amount: Number(cmp.expected_residual_income ?? 0) },
    { name: 'Stress Residual', amount: Number(cmp.stress_residual_income ?? 0) },
    { name: 'Max EMI (Expected)', amount: Number(cmp.max_sustainable_emi_expected ?? 0) },
    { name: 'Max EMI (Stress)', amount: Number(cmp.max_sustainable_emi_stress ?? 0) },
    ...(cmp.proposed_emi ? [{ name: 'Proposed EMI', amount: Number(cmp.proposed_emi) }] : []),
  ];

  // Chart 5: Expense, Obligation & Liquidity Breakdown
  const expenseLiquidityData = [
    { name: 'Essential Exp.', amount: Number(cmp.essential_monthly_expenses ?? 0) },
    { name: 'Discretionary Exp.', amount: Number(cmp.discretionary_monthly_expenses ?? 0) },
    { name: 'Existing Debt', amount: Number(cmp.existing_monthly_obligations ?? 0) },
    { name: 'Eligible Liquidity', amount: Number(cmp.eligible_liquid_reserves ?? 0) },
    { name: 'Min Reserve Req.', amount: Number(cmp.required_minimum_liquidity_reserve ?? 0) },
  ];

  return (
    <div className="space-y-6">
      {/* Assessment Overview & Report Actions */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-foreground">
                Fixed-vs-Variable Income &amp; Affordability Comparison
              </h2>
              <Badge variant="outline">{comparison.applicant_segment}</Badge>
              {comparison.is_synthetic_demo && (
                <Badge variant="outline" className="border-amber-500/40 text-amber-600 dark:text-amber-300">
                  SYNTHETIC_TEST_DATA
                </Badge>
              )}
            </div>
            <p className="text-xs text-foreground-muted">
              Generated: {new Date(comparison.generated_at_utc).toLocaleString()} ({comparison.business_timezone}) ·
              Affordability ID: {ids.affordability_assessment_id || 'N/A'} ·
              Policy: {ids.affordability_policy_version || 'N/A'}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={() => setShowReportModal(true)}>
              <FileText className="size-4 mr-1.5" />
              View Explainable Report
            </Button>
            {ids.affordability_assessment_id && onDownloadPdf && (
              <Button
                size="sm"
                disabled={isDownloadingPdf}
                onClick={() => onDownloadPdf(ids.affordability_assessment_id!)}
              >
                <Download className="size-4 mr-1.5" />
                {isDownloadingPdf ? 'Generating PDF...' : 'Download PDF Report'}
              </Button>
            )}
          </div>
        </div>

        {/* Key Metrics Summary */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <Card className="p-3.5 space-y-1">
            <p className="text-xs text-foreground-muted">Affordability Classification</p>
            <p className="text-sm font-bold text-foreground">
              {cmp.affordability_classification || 'NOT_ASSESSED'}
            </p>
          </Card>
          <Card className="p-3.5 space-y-1">
            <p className="text-xs text-foreground-muted">Fixed Baseline Monthly</p>
            <p className="text-lg font-bold text-foreground">
              {cmp.fixed_baseline_monthly ? `${cur} ${Number(cmp.fixed_baseline_monthly).toLocaleString()}` : 'N/A'}
            </p>
          </Card>
          <Card className="p-3.5 space-y-1">
            <p className="text-xs text-foreground-muted">Max Sustainable EMI (Exp / Stress)</p>
            <p className="text-base font-bold text-foreground">
              {cmp.max_sustainable_emi_expected ? `${cur} ${Number(cmp.max_sustainable_emi_expected).toLocaleString()}` : 'N/A'}
              {' / '}
              {cmp.max_sustainable_emi_stress ? `${cur} ${Number(cmp.max_sustainable_emi_stress).toLocaleString()}` : 'N/A'}
            </p>
          </Card>
          <Card className="p-3.5 space-y-1">
            <p className="text-xs text-foreground-muted">Proposed EMI</p>
            <p className="text-lg font-bold text-foreground">
              {cmp.proposed_emi ? `${cur} ${Number(cmp.proposed_emi).toLocaleString()}` : 'Not Supplied'}
            </p>
          </Card>
        </div>
      </Card>

      {/* 5 Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Chart 1: Historical Income Timeline */}
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-foreground">1. Historical Income Timeline</h3>
            <div className="flex gap-1">
              <Button
                size="sm"
                variant={timelineGranularity === 'WEEKLY' ? 'default' : 'outline'}
                onClick={() => setTimelineGranularity('WEEKLY')}
              >
                Weekly
              </Button>
              <Button
                size="sm"
                variant={timelineGranularity === 'MONTHLY' ? 'default' : 'outline'}
                onClick={() => setTimelineGranularity('MONTHLY')}
              >
                Monthly
              </Button>
            </div>
          </div>
          {timelineData.length > 0 ? (
            <div className="h-56 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={timelineData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                  <XAxis dataKey="period" fontSize={10} />
                  <YAxis fontSize={10} />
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
                  <Area type="monotone" dataKey="netSettled" name="Net Settled" stroke="#472393" fill="#472393" fillOpacity={0.18} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-xs text-foreground-muted py-10 text-center">No historical multi-source timeline available.</p>
          )}
        </Card>

        {/* Chart 2: Income Source Breakdown */}
        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">2. Income Source Contribution Breakdown</h3>
          {sourceData.length > 0 ? (
            <div className="h-56 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sourceData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                  <XAxis dataKey="name" fontSize={10} />
                  <YAxis fontSize={10} />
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
                  <Bar dataKey="netSettled" name={`Net Settled (${cur})`} fill="#0EA5E9" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-xs text-foreground-muted py-10 text-center">No source breakdown available.</p>
          )}
        </Card>

        {/* Chart 3: Fixed vs Variable 3-Scenario Comparison */}
        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">3. Fixed Baseline vs. Variable Income Scenarios</h3>
          <div className="h-56 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={scenarioComparisonData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="name" fontSize={10} />
                <YAxis fontSize={10} />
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
                <Bar dataKey="amount" name={`Monthly (${cur})`} fill="#472393" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        {/* Chart 4: Residual Income vs Sustainable EMI */}
        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">4. Residual Income &amp; EMI Capacity</h3>
          <div className="h-56 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={capacityData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="name" fontSize={10} />
                <YAxis fontSize={10} />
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
                <Bar dataKey="amount" name={`Amount (${cur})`} fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Chart 5 + Explainability */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">5. Expenses, Obligations &amp; Liquidity Reserves</h3>
          <div className="h-56 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={expenseLiquidityData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                <XAxis dataKey="name" fontSize={10} />
                <YAxis fontSize={10} />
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
                <Legend />
                <Bar dataKey="amount" name={`Monthly / Balance (${cur})`} fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">Explainability &amp; Drivers</h3>
          <p className="text-xs text-foreground">{expl.classification_explanation || 'No affordability explanation yet.'}</p>

          {expl.positive_drivers.length > 0 && (
            <div className="space-y-1">
              <p className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">Positive Drivers</p>
              <ul className="space-y-1 text-xs text-foreground-muted">
                {expl.positive_drivers.map((d, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <CheckCircle2 className="size-3.5 text-emerald-500 shrink-0 mt-0.5" />
                    <span>{d}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {expl.negative_drivers.length > 0 && (
            <div className="space-y-1">
              <p className="text-xs font-semibold text-amber-600 dark:text-amber-400">Risk &amp; Vulnerability Drivers</p>
              <ul className="space-y-1 text-xs text-foreground-muted">
                {expl.negative_drivers.map((d, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <AlertTriangle className="size-3.5 text-amber-500 shrink-0 mt-0.5" />
                    <span>{d}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="pt-2 border-t border-border text-[11px] text-foreground-muted flex items-start gap-1.5">
            <Info className="size-3.5 shrink-0 mt-0.5" />
            <span>{comparison.limitations[comparison.limitations.length - 1]}</span>
          </div>
        </Card>
      </div>

      {/* In-Application HTML Explainable Report Modal */}
      {showReportModal && (
        <div
          className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Explainable CREDORA Report"
        >
          <Card className="w-full max-w-3xl max-h-[85vh] overflow-y-auto p-6 space-y-4 bg-background">
            <div className="flex items-start justify-between gap-2 border-b border-border pb-3">
              <div>
                <h3 className="text-base font-bold text-foreground">{comparison.title}</h3>
                <p className="text-xs text-foreground-muted">
                  {comparison.synthetic_label} · Generated {comparison.generated_at_utc}
                </p>
              </div>
              <Button size="sm" variant="outline" onClick={() => setShowReportModal(false)} aria-label="Close Report">
                <X className="size-4" />
              </Button>
            </div>

            <div className="space-y-3 text-xs">
              <p><strong>Applicant Reference:</strong> {comparison.applicant_reference} ({comparison.applicant_segment})</p>
              <p><strong>Affordability ID:</strong> {ids.affordability_assessment_id || 'N/A'} | <strong>Policy:</strong> {ids.affordability_policy_version || 'N/A'}</p>
              <p><strong>Simulation ID:</strong> {ids.simulation_run_id || 'N/A'} | <strong>Engine:</strong> {ids.simulation_engine_version || 'N/A'}</p>
              <p><strong>Classification:</strong> {cmp.affordability_classification || 'N/A'}</p>
              <p><strong>Explanation:</strong> {expl.classification_explanation || 'N/A'}</p>
              <p><strong>Methodology:</strong> {comparison.methodology_summary}</p>
              <div>
                <strong>Limitations &amp; Non-Guarantee Statement:</strong>
                <ul className="list-disc pl-5 mt-1 space-y-1 text-foreground-muted">
                  {comparison.limitations.map((l, idx) => (
                    <li key={idx}>{l}</li>
                  ))}
                </ul>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
