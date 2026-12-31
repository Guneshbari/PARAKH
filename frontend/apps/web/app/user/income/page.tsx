'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { Plus, RefreshCw, AlertCircle, CheckCircle2, Wallet } from 'lucide-react';
import {
  api,
  ApiError,
  type BackendAffordabilityAssessmentRequest,
  type BackendAffordabilityAssessmentResponse,
  type BackendFlexiCreditComparisonResponse,
  type BackendIncomeEventResponse,
  type BackendIncomeEventStatus,
  type BackendIncomeEventType,
  type BackendIncomeSourceCategory,
  type BackendIncomeSourceResponse,
  type BackendIncomeSummaryResponse,
  type BackendSimulationRequest,
  type BackendSimulationRunResponse,
} from '@parakh/api';
import { useAuth } from '@/components/auth/AuthContext';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { IncomeSourceTimeline } from '@/components/shared/IncomeSourceTimeline';
import { ScenarioComparisonPanel } from '@/components/shared/ScenarioComparisonPanel';
import { AffordabilityAssessmentCard } from '@/components/shared/AffordabilityAssessmentCard';
import { FlexiCreditComparisonDashboard } from '@/components/shared/FlexiCreditComparisonDashboard';
import { RepaymentOptimizerPanel } from '@/components/shared/RepaymentOptimizerPanel';
import { FinancialMonitoringPanel } from '@/components/shared/FinancialMonitoringPanel';
import { LocalizedExplanationBanner } from '@/components/shared/LocalizedExplanationBanner';

const CATEGORIES: BackendIncomeSourceCategory[] = [
  'DELIVERY_PLATFORM',
  'RIDE_HAILING',
  'FREELANCE',
  'DAILY_WAGE',
  'PART_TIME_EMPLOYMENT',
  'OTHER_PLATFORM',
  'OTHER',
];

export default function UserIncomePage() {
  const { user, isLoading: authLoading } = useAuth();
  const [sources, setSources] = useState<BackendIncomeSourceResponse[]>([]);
  const [summary, setSummary] = useState<BackendIncomeSummaryResponse | null>(null);
  const [selectedSourceId, setSelectedSourceId] = useState<string>('');
  const [events, setEvents] = useState<BackendIncomeEventResponse[]>([]);
  const [simulations, setSimulations] = useState<BackendSimulationRunResponse[]>([]);
  const [activeSimulation, setActiveSimulation] = useState<BackendSimulationRunResponse | null>(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [affordability, setAffordability] = useState<BackendAffordabilityAssessmentResponse | null>(null);
  const [isEvaluatingAffordability, setIsEvaluatingAffordability] = useState(false);
  const [comparison, setComparison] = useState<BackendFlexiCreditComparisonResponse | null>(null);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Create source form
  const [displayName, setDisplayName] = useState('');
  const [sourceIdentifier, setSourceIdentifier] = useState('');
  const [category, setCategory] = useState<BackendIncomeSourceCategory>('DELIVERY_PLATFORM');
  const [cadenceDays, setCadenceDays] = useState('7');

  // Ingest event form
  const [grossAmount, setGrossAmount] = useState('');
  const [externalId, setExternalId] = useState('');
  const [eventType, setEventType] = useState<BackendIncomeEventType>('PAYOUT');
  const [eventStatus, setEventStatus] = useState<BackendIncomeEventStatus>('SETTLED');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [srcList, sum, simList, affList, cmp] = await Promise.all([
        api.listIncomeSources(),
        api.getIncomeSummary(),
        api.listIncomeSimulations().catch(() => []),
        api.listAffordabilityAssessments().catch(() => []),
        api.getFlexiCreditComparison().catch(() => null),
      ]);
      setSources(srcList);
      setSummary(sum);
      setSimulations(simList);
      if (cmp) {
        setComparison(cmp);
      }
      if (simList.length > 0) {
        setActiveSimulation((prev) => prev || simList[0]);
      }
      if (affList.length > 0) {
        setAffordability((prev) => prev || affList[0]);
      }
      if (srcList.length > 0) {
        const activeId = selectedSourceId || srcList[0].id;
        setSelectedSourceId(activeId);
        const evs = await api.listIncomeEvents(activeId);
        setEvents(evs);
      } else {
        setEvents([]);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError('Unable to load multi-source income data.');
      }
    } finally {
      setLoading(false);
    }
  }, [selectedSourceId]);

  useEffect(() => {
    if (!authLoading && user) {
      const timer = setTimeout(() => {
        void loadAll();
      }, 0);
      return () => clearTimeout(timer);
    }
    return undefined;
  }, [authLoading, user, loadAll]);

  const handleSelectSource = async (sourceId: string) => {
    setSelectedSourceId(sourceId);
    try {
      const evs = await api.listIncomeEvents(sourceId);
      setEvents(evs);
    } catch {
      setEvents([]);
    }
  };

  const handleCreateSource = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      const created = await api.createIncomeSource({
        display_name: displayName.trim(),
        source_identifier: sourceIdentifier.trim(),
        category,
        currency: 'INR',
        provenance: 'SELF_DECLARED',
        expected_cadence_days: cadenceDays ? Number(cadenceDays) : null,
      });
      setDisplayName('');
      setSourceIdentifier('');
      setSelectedSourceId(created.id);
      setFeedback(`Added income source "${created.display_name}".`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create income source.');
    }
  };

  const handleToggleStatus = async (src: BackendIncomeSourceResponse) => {
    setError(null);
    try {
      const nextStatus = src.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE';
      await api.updateIncomeSource(src.id, { status: nextStatus });
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update source status.');
    }
  };

  const handleIngestEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSourceId) return;
    setError(null);
    setFeedback(null);
    try {
      const res = await api.ingestIncomeEvent(selectedSourceId, {
        external_event_id: externalId.trim() || null,
        event_type: eventType,
        status: eventStatus,
        gross_amount: grossAmount.trim(),
        currency: 'INR',
        occurred_at: new Date().toISOString(),
        provenance: 'SELF_DECLARED',
      });
      setGrossAmount('');
      setExternalId('');
      setFeedback(
        res.is_duplicate
          ? 'Duplicate event detected — existing record preserved (idempotent).'
          : 'Income event ingested and consolidated.'
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to ingest income event.');
    }
  };

  const handleRunSimulation = async (req: BackendSimulationRequest) => {
    setIsSimulating(true);
    setError(null);
    try {
      const created = await api.createIncomeSimulation(req);
      setActiveSimulation(created);
      setSimulations((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to run income simulation.');
    } finally {
      setIsSimulating(false);
    }
  };

  const handleEvaluateAffordability = async (req: BackendAffordabilityAssessmentRequest) => {
    setIsEvaluatingAffordability(true);
    setError(null);
    try {
      const created = await api.createAffordabilityAssessment({
        ...req,
        simulation_run_id: activeSimulation?.id || null,
      });
      setAffordability(created);
      const cmp = await api.getFlexiCreditComparison().catch(() => null);
      if (cmp) setComparison(cmp);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to evaluate affordability.');
    } finally {
      setIsEvaluatingAffordability(false);
    }
  };

  const handleDownloadPdf = async (assessmentId: string) => {
    setIsDownloadingPdf(true);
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
      setError(err instanceof ApiError ? err.message : 'Failed to download report PDF.');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-4 sm:p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground flex items-center gap-2">
            <Wallet className="size-6 text-primary" />
            Multi-Source Income Aggregation
          </h1>
          <p className="text-sm text-foreground-muted">
            Consolidate payouts across delivery, ride-hailing, freelance, daily-wage, and part-time sources.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={loadAll} disabled={loading}>
          <RefreshCw className={`size-4 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {error && (
        <Card className="p-4 border-destructive/40 bg-destructive/10 text-sm text-destructive flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          <span>{error}</span>
        </Card>
      )}

      {feedback && (
        <Card className="p-4 border-emerald-500/40 bg-emerald-500/10 text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="size-4 shrink-0" />
          <span>{feedback}</span>
        </Card>
      )}

      {summary && <IncomeSourceTimeline summary={summary} />}

      <ScenarioComparisonPanel
        runs={simulations}
        activeRun={activeSimulation}
        onSelectRun={setActiveSimulation}
        onRunSimulation={handleRunSimulation}
        isRunning={isSimulating}
      />

      <AffordabilityAssessmentCard
        assessment={affordability}
        onEvaluate={handleEvaluateAffordability}
        isEvaluating={isEvaluatingAffordability}
      />

      {affordability && (
        <LocalizedExplanationBanner domain="AFFORDABILITY" sourceId={affordability.id} />
      )}

      {comparison && (
        <FlexiCreditComparisonDashboard
          comparison={comparison}
          onDownloadPdf={handleDownloadPdf}
          isDownloadingPdf={isDownloadingPdf}
        />
      )}

      {affordability && (
        <RepaymentOptimizerPanel
          affordabilityAssessmentId={affordability.id}
          simulationRunId={activeSimulation?.id || affordability.simulation_run_id}
          currency={affordability.currency}
          isReviewer={false}
        />
      )}

      <FinancialMonitoringPanel currency={affordability?.currency || 'INR'} isReviewer={false} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Add Income Source */}
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-foreground">Register Income Source</h2>
          <form onSubmit={handleCreateSource} className="space-y-3">
            <div>
              <label className="text-xs font-medium text-foreground-muted">Display Name</label>
              <Input
                required
                minLength={2}
                placeholder="e.g. QuickDeliver Partner"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium text-foreground-muted">Source Identifier</label>
                <Input
                  required
                  minLength={2}
                  placeholder="e.g. qd-partner-01"
                  value={sourceIdentifier}
                  onChange={(e) => setSourceIdentifier(e.target.value)}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-foreground-muted">Category</label>
                <select
                  aria-label="Income Source Category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value as BackendIncomeSourceCategory)}
                  className="w-full h-9 rounded-md border border-border bg-background px-3 text-sm"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="text-xs font-medium text-foreground-muted">Expected Cadence (Days)</label>
              <Input
                type="number"
                min={1}
                max={365}
                value={cadenceDays}
                onChange={(e) => setCadenceDays(e.target.value)}
              />
            </div>
            <Button type="submit" size="sm">
              <Plus className="size-4 mr-1.5" />
              Add Source
            </Button>
          </form>
        </Card>

        {/* Ingest Income Event */}
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-foreground">Record Income Event</h2>
          {sources.length === 0 ? (
            <p className="text-sm text-foreground-muted">Register an income source first to record events.</p>
          ) : (
            <form onSubmit={handleIngestEvent} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-foreground-muted">Target Source</label>
                <select
                  aria-label="Target Income Source"
                  value={selectedSourceId}
                  onChange={(e) => handleSelectSource(e.target.value)}
                  className="w-full h-9 rounded-md border border-border bg-background px-3 text-sm"
                >
                  {sources.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.display_name} ({s.category})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-foreground-muted">Amount (INR)</label>
                  <Input
                    required
                    type="number"
                    step="0.01"
                    min="0.01"
                    placeholder="2500.00"
                    value={grossAmount}
                    onChange={(e) => setGrossAmount(e.target.value)}
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-muted">External Payout ID (Optional)</label>
                  <Input
                    placeholder="e.g. payout-w12"
                    value={externalId}
                    onChange={(e) => setExternalId(e.target.value)}
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-foreground-muted">Event Type</label>
                  <select
                    aria-label="Event Type"
                    value={eventType}
                    onChange={(e) => setEventType(e.target.value as BackendIncomeEventType)}
                    className="w-full h-9 rounded-md border border-border bg-background px-3 text-sm"
                  >
                    <option value="PAYOUT">PAYOUT</option>
                    <option value="BONUS">BONUS</option>
                    <option value="INCENTIVE">INCENTIVE</option>
                    <option value="ADJUSTMENT">ADJUSTMENT</option>
                    <option value="REVERSAL">REVERSAL</option>
                    <option value="REFUND">REFUND</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-foreground-muted">Settlement Status</label>
                  <select
                    aria-label="Settlement Status"
                    value={eventStatus}
                    onChange={(e) => setEventStatus(e.target.value as BackendIncomeEventStatus)}
                    className="w-full h-9 rounded-md border border-border bg-background px-3 text-sm"
                  >
                    <option value="SETTLED">SETTLED</option>
                    <option value="PENDING">PENDING</option>
                    <option value="DELAYED">DELAYED</option>
                    <option value="REVERSED">REVERSED</option>
                    <option value="REFUNDED">REFUNDED</option>
                    <option value="FAILED">FAILED</option>
                  </select>
                </div>
              </div>
              <Button type="submit" size="sm">
                Record Event
              </Button>
            </form>
          )}
        </Card>
      </div>

      {/* Sources & Event History */}
      {sources.length > 0 && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-foreground">Registered Sources &amp; Recent Events</h2>
            <div className="flex flex-wrap gap-2">
              {sources.map((s) => (
                <div key={s.id} className="flex items-center gap-1.5 border border-border rounded-md px-2.5 py-1 text-xs">
                  <button
                    type="button"
                    onClick={() => handleSelectSource(s.id)}
                    className={`font-medium ${selectedSourceId === s.id ? 'text-primary underline' : 'text-foreground'}`}
                  >
                    {s.display_name}
                  </button>
                  <Badge variant="outline" className="text-[10px]">
                    {s.status}
                  </Badge>
                  <button
                    type="button"
                    onClick={() => handleToggleStatus(s)}
                    className="text-foreground-muted hover:text-foreground underline ml-1"
                  >
                    {s.status === 'ACTIVE' ? 'Deactivate' : 'Activate'}
                  </button>
                </div>
              ))}
            </div>
          </div>

          {events.length === 0 ? (
            <p className="text-sm text-foreground-muted">No events recorded for the selected source.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="border-b border-border text-xs text-foreground-muted uppercase">
                    <th className="py-2 pr-3">Occurred (UTC)</th>
                    <th className="py-2 pr-3">Type</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Amount</th>
                    <th className="py-2">External ID / Provenance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/50">
                  {events.map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-2 pr-3 text-xs">{new Date(ev.occurred_at_utc).toLocaleString()}</td>
                      <td className="py-2 pr-3 text-xs">{ev.event_type}</td>
                      <td className="py-2 pr-3">
                        <Badge variant="outline" className="text-xs">
                          {ev.status}
                        </Badge>
                      </td>
                      <td className="py-2 pr-3 font-medium">
                        {ev.currency} {ev.gross_amount}
                      </td>
                      <td className="py-2 text-xs text-foreground-muted">
                        {ev.external_event_id || 'fingerprint'} · {ev.provenance}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
