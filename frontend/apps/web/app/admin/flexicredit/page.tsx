'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Layers, Play, RefreshCw, Sparkles, AlertCircle } from 'lucide-react';
import {
  api,
  ApiError,
  type BackendFlexiCreditComparisonResponse,
  type BackendFlexiCreditDemoProfileSummary,
} from '@parakh/api';
import { useAuth } from '@/components/auth/AuthContext';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { FlexiCreditComparisonDashboard } from '@/components/shared/FlexiCreditComparisonDashboard';
import { RepaymentOptimizerPanel } from '@/components/shared/RepaymentOptimizerPanel';
import { FinancialMonitoringPanel } from '@/components/shared/FinancialMonitoringPanel';
import { WorkerFairnessReportPanel } from '@/components/shared/WorkerFairnessReportPanel';

export default function AdminFlexiCreditDemoPage() {
  const { user, isLoading: authLoading } = useAuth();
  const [profiles, setProfiles] = useState<BackendFlexiCreditDemoProfileSummary[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('');
  const [comparison, setComparison] = useState<BackendFlexiCreditComparisonResponse | null>(null);
  const [wasNewlyGenerated, setWasNewlyGenerated] = useState<boolean>(false);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [proposedEmi, setProposedEmi] = useState('3500');
  const [essentialExpenses, setEssentialExpenses] = useState('8000');
  const [existingObligations] = useState('1000');
  const [liquidReserves, setLiquidReserves] = useState('12000');

  const loadProfiles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listFlexiCreditDemoProfiles();
      setProfiles(list);
      if (list.length > 0 && !selectedProfileId) {
        setSelectedProfileId(list[0].applicant_profile_id);
        const cmp = await api.getFlexiCreditComparison(list[0].applicant_profile_id);
        setComparison(cmp);
        setWasNewlyGenerated(false);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load synthetic profiles.');
    } finally {
      setLoading(false);
    }
  }, [selectedProfileId]);

  useEffect(() => {
    if (!authLoading && user) {
      const timer = setTimeout(() => {
        void loadProfiles();
      }, 0);
      return () => clearTimeout(timer);
    }
    return undefined;
  }, [authLoading, user, loadProfiles]);

  const handleProvisionDemos = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.provisionFlexiCreditDemoProfiles();
      setProfiles(list);
      if (list.length > 0) {
        setSelectedProfileId(list[0].applicant_profile_id);
        const cmp = await api.getFlexiCreditComparison(list[0].applicant_profile_id);
        setComparison(cmp);
        setWasNewlyGenerated(false);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to provision synthetic demo profiles.');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectProfile = async (profileId: string) => {
    setSelectedProfileId(profileId);
    setError(null);
    try {
      const cmp = await api.getFlexiCreditComparison(profileId);
      setComparison(cmp);
      setWasNewlyGenerated(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load comparison.');
    }
  };

  const handleRunAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProfileId) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.runReviewerFlexiCreditAnalysis(selectedProfileId, {
        proposed_emi: proposedEmi,
        essential_monthly_expenses: essentialExpenses,
        existing_monthly_obligations: existingObligations,
        liquid_reserves: liquidReserves,
        horizon: '3_MONTHS',
        granularity: 'MONTHLY',
        seed: 42,
      });
      setComparison(res.comparison);
      setWasNewlyGenerated(res.was_newly_generated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to execute FlexiCredit analysis.');
    } finally {
      setRunning(false);
    }
  };

  const handleDownloadPdf = async (assessmentId: string) => {
    setDownloading(true);
    setError(null);
    try {
      const blob = await api.downloadFlexiCreditReportPdf(assessmentId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `flexicredit-report-${assessmentId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to download PDF report.');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-4 sm:p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground flex items-center gap-2">
            <Layers className="size-6 text-primary" />
            FlexiCredit Reviewer Demonstration &amp; Report
          </h1>
          <p className="text-sm text-foreground-muted">
            Select a synthetic Gig Worker profile, run scenario &amp; affordability analysis, and inspect the explainable report.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={handleProvisionDemos} disabled={loading}>
            <Sparkles className="size-4 mr-1.5" />
            Provision Synthetic Gig Workers
          </Button>
          <Button size="sm" variant="outline" onClick={loadProfiles} disabled={loading}>
            <RefreshCw className={`size-4 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {error && (
        <Card className="p-4 border-destructive/40 bg-destructive/10 text-sm text-destructive flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          <span>{error}</span>
        </Card>
      )}

      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-foreground">Synthetic Profile &amp; Analysis Controls</h2>
          {comparison && (
            <Badge variant="outline">
              {wasNewlyGenerated ? 'Newly Generated Assessment' : 'Retrieved Persisted Assessment'}
            </Badge>
          )}
        </div>

        {profiles.length === 0 ? (
          <p className="text-sm text-foreground-muted">
            No synthetic profiles provisioned yet. Click &ldquo;Provision Synthetic Gig Workers&rdquo; to load multi-source demo profiles.
          </p>
        ) : (
          <form onSubmit={handleRunAnalysis} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
            <div className="lg:col-span-2">
              <label className="text-xs font-medium text-foreground-muted">Synthetic Gig Worker</label>
              <select
                aria-label="Synthetic Gig Worker Profile"
                value={selectedProfileId}
                onChange={(e) => handleSelectProfile(e.target.value)}
                className="w-full h-9 rounded-md border border-border bg-background px-2.5 text-xs"
              >
                {profiles.map((p) => (
                  <option key={p.applicant_profile_id} value={p.applicant_profile_id}>
                    {p.email} ({p.source_count} sources)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-foreground-muted">Proposed EMI</label>
              <Input required type="number" min="1" step="0.01" value={proposedEmi} onChange={(e) => setProposedEmi(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-foreground-muted">Essential Exp.</label>
              <Input required type="number" min="0" step="0.01" value={essentialExpenses} onChange={(e) => setEssentialExpenses(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-foreground-muted">Liquid Reserves</label>
              <Input required type="number" min="0" step="0.01" value={liquidReserves} onChange={(e) => setLiquidReserves(e.target.value)} />
            </div>
            <Button type="submit" size="sm" disabled={running}>
              <Play className="size-4 mr-1.5" />
              {running ? 'Running...' : 'Run Analysis'}
            </Button>
          </form>
        )}
      </Card>

      {comparison && (
        <FlexiCreditComparisonDashboard
          comparison={comparison}
          onDownloadPdf={handleDownloadPdf}
          isDownloadingPdf={downloading}
        />
      )}

      {selectedProfileId && comparison && (
        <RepaymentOptimizerPanel
          applicantProfileId={selectedProfileId}
          affordabilityAssessmentId={comparison.source_identifiers.affordability_assessment_id}
          simulationRunId={comparison.source_identifiers.simulation_run_id}
          currency={comparison.currency}
          isReviewer={true}
        />
      )}

      {selectedProfileId && (
        <FinancialMonitoringPanel
          applicantProfileId={selectedProfileId}
          currency={comparison?.currency || 'INR'}
          isReviewer={true}
        />
      )}

      <WorkerFairnessReportPanel />
    </div>
  );
}
