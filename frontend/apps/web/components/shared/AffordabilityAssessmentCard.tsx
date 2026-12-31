'use client';

import React, { useState } from 'react';
import { ShieldCheck, AlertTriangle, Info, Calculator } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import type {
  BackendAffordabilityAssessmentRequest,
  BackendAffordabilityAssessmentResponse,
} from '@parakh/api';

interface AffordabilityAssessmentCardProps {
  assessment: BackendAffordabilityAssessmentResponse | null;
  onEvaluate?: (req: BackendAffordabilityAssessmentRequest) => Promise<void>;
  isEvaluating?: boolean;
  readOnly?: boolean;
}

const CLASSIFICATION_STYLES: Record<string, { label: string; className: string }> = {
  AFFORDABLE_ALL_SCENARIOS: {
    label: 'Affordable (All Scenarios)',
    className: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  },
  EXPECTED_AFFORDABLE_STRESS_VULNERABLE: {
    label: 'Expected Affordable · Stress Vulnerable',
    className: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30',
  },
  UNAFFORDABLE_EXPECTED: {
    label: 'Unaffordable (Expected Case)',
    className: 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30',
  },
  INSUFFICIENT_EVIDENCE: {
    label: 'Insufficient Evidence',
    className: 'bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30',
  },
};

export function AffordabilityAssessmentCard({
  assessment,
  onEvaluate,
  isEvaluating = false,
  readOnly = false,
}: AffordabilityAssessmentCardProps) {
  const [proposedEmi, setProposedEmi] = useState('3000');
  const [essentialExpenses, setEssentialExpenses] = useState('8000');
  const [existingObligations, setExistingObligations] = useState('1000');
  const [liquidReserves, setLiquidReserves] = useState('12000');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!onEvaluate) return;
    await onEvaluate({
      proposed_emi: proposedEmi,
      currency: 'INR',
      essential_monthly_expenses: essentialExpenses,
      existing_monthly_obligations: existingObligations,
      liquid_reserves: liquidReserves,
      liquidity_as_of_date: new Date().toISOString().slice(0, 10),
    });
  };

  const badgeStyle = assessment
    ? CLASSIFICATION_STYLES[assessment.classification] || CLASSIFICATION_STYLES.INSUFFICIENT_EVIDENCE
    : null;

  return (
    <Card className="p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-foreground flex items-center gap-2">
            <Calculator className="size-5 text-primary" />
            Dedicated Repayment Affordability Assessment
          </h2>
          <p className="text-xs text-foreground-muted">
            Deterministic repayment capacity (separate from credit-risk probability and loan approval).
          </p>
        </div>
        {assessment && badgeStyle && (
          <Badge className={`border ${badgeStyle.className}`}>{badgeStyle.label}</Badge>
        )}
      </div>

      {!readOnly && onEvaluate && (
        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
          <div>
            <label className="text-xs font-medium text-foreground-muted">Proposed EMI (INR)</label>
            <Input required type="number" min="1" step="0.01" value={proposedEmi} onChange={(e) => setProposedEmi(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-foreground-muted">Essential Expenses / mo</label>
            <Input required type="number" min="0" step="0.01" value={essentialExpenses} onChange={(e) => setEssentialExpenses(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-foreground-muted">Existing Obligations / mo</label>
            <Input required type="number" min="0" step="0.01" value={existingObligations} onChange={(e) => setExistingObligations(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-foreground-muted">Liquid Reserves</label>
            <Input required type="number" min="0" step="0.01" value={liquidReserves} onChange={(e) => setLiquidReserves(e.target.value)} />
          </div>
          <Button type="submit" size="sm" disabled={isEvaluating}>
            {isEvaluating ? 'Evaluating...' : 'Check Affordability'}
          </Button>
        </form>
      )}

      {!assessment ? (
        <p className="text-sm text-foreground-muted py-4 text-center">
          Run an affordability check to evaluate sustainable repayment capacity across Optimistic, Expected, and Stress scenarios.
        </p>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <Card className="p-3.5 space-y-1">
              <p className="text-xs text-foreground-muted">Proposed EMI</p>
              <p className="text-lg font-bold">{assessment.currency} {Number(assessment.proposed_emi).toLocaleString()}</p>
            </Card>
            <Card className="p-3.5 space-y-1">
              <p className="text-xs text-foreground-muted">Max Sustainable (Expected)</p>
              <p className="text-lg font-bold">
                {assessment.max_sustainable_emi_expected != null
                  ? `${assessment.currency} ${Number(assessment.max_sustainable_emi_expected).toLocaleString()}`
                  : 'N/A'}
              </p>
            </Card>
            <Card className="p-3.5 space-y-1">
              <p className="text-xs text-foreground-muted">Max Sustainable (Stress)</p>
              <p className="text-lg font-bold">
                {assessment.max_sustainable_emi_stress != null
                  ? `${assessment.currency} ${Number(assessment.max_sustainable_emi_stress).toLocaleString()}`
                  : 'N/A'}
              </p>
            </Card>
            <Card className="p-3.5 space-y-1">
              <p className="text-xs text-foreground-muted">Liquidity Reserve vs Min Required</p>
              <p className="text-sm font-semibold">
                {assessment.eligible_liquid_reserves ?? 'N/A'} / {assessment.required_minimum_liquidity_reserve ?? 'N/A'}
              </p>
            </Card>
          </div>

          {assessment.scenario_breakdown && Object.keys(assessment.scenario_breakdown).length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-border text-foreground-muted uppercase">
                    <th className="py-2 pr-3">Scenario</th>
                    <th className="py-2 pr-3">Income / mo</th>
                    <th className="py-2 pr-3">Eff. Residual</th>
                    <th className="py-2 pr-3">Max EMI</th>
                    <th className="py-2 pr-3">Total DTI</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/50">
                  {(['OPTIMISTIC', 'EXPECTED', 'STRESS'] as const).map((key) => {
                    const row = assessment.scenario_breakdown?.[key];
                    if (!row) return null;
                    return (
                      <tr key={key}>
                        <td className="py-2 pr-3 font-semibold">{row.scenario}</td>
                        <td className="py-2 pr-3">{assessment.currency} {Number(row.monthly_income).toLocaleString()}</td>
                        <td className="py-2 pr-3">{assessment.currency} {Number(row.effective_residual_income).toLocaleString()}</td>
                        <td className="py-2 pr-3">{assessment.currency} {Number(row.max_sustainable_emi).toLocaleString()}</td>
                        <td className="py-2 pr-3">{row.total_debt_to_income_ratio ?? 'N/A'}</td>
                        <td className="py-2">
                          {row.is_affordable ? (
                            <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                              <ShieldCheck className="size-3.5" /> Affordable
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-rose-600 dark:text-rose-400">
                              <AlertTriangle className="size-3.5" /> Breach
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <p className="text-xs text-foreground">{assessment.explanation}</p>
          <p className="text-[11px] text-foreground-muted flex items-center gap-1.5">
            <Info className="size-3.5 shrink-0" />
            <span>Policy: {assessment.policy_version} · {assessment.limitations?.[0]}</span>
          </p>
        </div>
      )}
    </Card>
  );
}
