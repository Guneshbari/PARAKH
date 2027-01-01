'use client';

import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  Bell,
  CheckCircle2,
  History,
  Info,
  Play,
  ShieldAlert,
} from 'lucide-react';
import {
  api,
  ApiError,
  type BackendFinancialWarningEventResponse,
  type BackendFinancialWarningResponse,
  type BackendMonitoringEvaluationResponse,
  type BackendMonitoringSummaryResponse,
  type BackendSignalCode,
  type BackendWarningNotificationResponse,
  type BackendWarningSeverity,
  type BackendWarningStatus,
} from '@parakh/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

interface FinancialMonitoringPanelProps {
  applicantProfileId?: string;
  currency?: string;
  isReviewer?: boolean;
}

const SEV_BADGE: Record<BackendWarningSeverity, 'outline' | 'secondary' | 'riskModerate' | 'riskHigher'> = {
  INFO: 'outline',
  LOW: 'secondary',
  MODERATE: 'riskModerate',
  HIGH: 'riskHigher',
  CRITICAL: 'riskHigher',
};

const STATUS_BADGE: Record<BackendWarningStatus, 'riskModerate' | 'secondary' | 'mint' | 'outline'> = {
  ACTIVE: 'riskModerate',
  ACKNOWLEDGED: 'secondary',
  RESOLVED: 'mint',
  SUPERSEDED: 'outline',
  EXPIRED: 'outline',
};

export function FinancialMonitoringPanel({
  applicantProfileId,
  currency = 'INR',
  isReviewer = false,
}: FinancialMonitoringPanelProps) {
  const [summary, setSummary] = useState<BackendMonitoringSummaryResponse | null>(null);
  const [warnings, setWarnings] = useState<BackendFinancialWarningResponse[]>([]);
  const [notifications, setNotifications] = useState<BackendWarningNotificationResponse[]>([]);
  const [latestEval, setLatestEval] = useState<BackendMonitoringEvaluationResponse | null>(null);
  const [historyFor, setHistoryFor] = useState<{
    warningId: string;
    events: BackendFinancialWarningEventResponse[];
  } | null>(null);
  const [statusFilter, setStatusFilter] = useState<BackendWarningStatus | ''>('');
  const [signalFilter, setSignalFilter] = useState<BackendSignalCode | ''>('');
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api.getMonitoringSummary(applicantProfileId),
      api.listMonitoringWarnings({
        applicant_profile_id: applicantProfileId,
        status: statusFilter || undefined,
        signal_code: signalFilter || undefined,
      }),
      api.listMonitoringNotifications({ applicant_profile_id: applicantProfileId }),
    ])
      .then(([sumRes, warnRes, notifRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setWarnings(warnRes);
        setNotifications(notifRes);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : 'Failed to load financial stress monitoring.');
      });
    return () => {
      cancelled = true;
    };
  }, [applicantProfileId, statusFilter, signalFilter]);

  const refreshMonitoring = async () => {
    const [sumRes, warnRes, notifRes] = await Promise.all([
      api.getMonitoringSummary(applicantProfileId),
      api.listMonitoringWarnings({
        applicant_profile_id: applicantProfileId,
        status: statusFilter || undefined,
        signal_code: signalFilter || undefined,
      }),
      api.listMonitoringNotifications({ applicant_profile_id: applicantProfileId }),
    ]);
    setSummary(sumRes);
    setWarnings(warnRes);
    setNotifications(notifRes);
  };

  const handleMarkNotificationRead = async (notificationId: string) => {
    try {
      const updated = await api.markMonitoringNotificationRead(notificationId);
      setNotifications((prev) =>
        prev.map((n) => (n.id === notificationId ? updated : n))
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to mark notification as read.');
    }
  };

  const handleRunEvaluation = async () => {
    setRunning(true);
    setError(null);
    try {
      const ev = await api.runMonitoringEvaluation({
        applicant_profile_id: applicantProfileId,
        currency,
      });
      setLatestEval(ev);
      await refreshMonitoring();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to run monitoring evaluation.');
    } finally {
      setRunning(false);
    }
  };

  const handleAcknowledge = async (warningId: string) => {
    setError(null);
    try {
      await api.acknowledgeMonitoringWarning(warningId);
      await refreshMonitoring();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to acknowledge warning.');
    }
  };

  const handleResolve = async (warningId: string) => {
    setError(null);
    try {
      await api.resolveMonitoringWarning(warningId);
      await refreshMonitoring();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to resolve warning.');
    }
  };

  const handleViewHistory = async (warningId: string) => {
    setError(null);
    try {
      const events = await api.getWarningHistory(warningId);
      setHistoryFor({ warningId, events });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load warning history.');
    }
  };

  return (
    <Card className="p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-foreground flex items-center gap-2">
            <Activity className="size-4 text-primary" />
            Early-Warning &amp; Financial Stress Monitoring
          </h3>
          <p className="text-xs text-foreground-muted mt-0.5">
            Tracks observable payout declines, income gaps, expense/obligation increases, liquidity drops, and repeated scenario shortfalls.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {summary && summary.unread_notification_count > 0 && (
            <Badge variant="riskModerate">
              <Bell className="size-3 mr-1" />
              {summary.unread_notification_count} In-App Notice(s)
            </Badge>
          )}
          <Button size="sm" onClick={handleRunEvaluation} disabled={running}>
            <Play className="size-3.5 mr-1.5" />
            {running ? 'Evaluating...' : 'Run Stress Check'}
          </Button>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="rounded-md border border-border p-3">
            <div className="text-foreground-muted">Active Warnings</div>
            <div className="text-lg font-bold text-foreground">{summary.active_warning_count}</div>
          </div>
          <div className="rounded-md border border-border p-3">
            <div className="text-foreground-muted">Highest Severity</div>
            <div className="mt-1">
              <Badge variant={summary.highest_active_severity ? SEV_BADGE[summary.highest_active_severity] : 'outline'}>
                {summary.highest_active_severity ?? 'NONE'}
              </Badge>
            </div>
          </div>
          <div className="rounded-md border border-border p-3">
            <div className="text-foreground-muted">Insufficient Evidence Signals</div>
            <div className="text-lg font-bold text-foreground">{summary.insufficient_evidence_signals}</div>
          </div>
          <div className="rounded-md border border-border p-3">
            <div className="text-foreground-muted">Monitoring Freshness</div>
            <div className="mt-1">
              <Badge variant={summary.is_monitoring_fresh ? 'mint' : 'riskModerate'}>
                {summary.is_monitoring_fresh ? 'CURRENT' : 'STALE / NOT RUN'}
              </Badge>
            </div>
          </div>
        </div>
      )}

      {latestEval && (
        <div className="rounded-md bg-surface-muted/60 p-3 text-xs text-foreground">
          <div className="font-medium">{latestEval.summary}</div>
          <div className="text-foreground-muted mt-1">
            Policy: <code>{latestEval.monitoring_policy_version}</code> | As-of: {latestEval.as_of_date}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as BackendWarningStatus | '')}
          className="rounded border border-border bg-surface px-2.5 py-1.5 text-foreground"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">ACTIVE</option>
          <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
          <option value="RESOLVED">RESOLVED</option>
        </select>
        <select
          value={signalFilter}
          onChange={(e) => setSignalFilter(e.target.value as BackendSignalCode | '')}
          className="rounded border border-border bg-surface px-2.5 py-1.5 text-foreground"
        >
          <option value="">All Signal Families</option>
          <option value="PAYOUT_DECLINE">PAYOUT_DECLINE</option>
          <option value="INCOME_GAP">INCOME_GAP</option>
          <option value="REDUCED_WORK_ACTIVITY">REDUCED_WORK_ACTIVITY</option>
          <option value="ESSENTIAL_EXPENSE_INCREASE">ESSENTIAL_EXPENSE_INCREASE</option>
          <option value="OBLIGATION_INCREASE">OBLIGATION_INCREASE</option>
          <option value="LIQUIDITY_BUFFER_DECLINE">LIQUIDITY_BUFFER_DECLINE</option>
          <option value="REPEATED_SCENARIO_SHORTFALL">REPEATED_SCENARIO_SHORTFALL</option>
        </select>
      </div>

      {warnings.length === 0 ? (
        <div className="rounded-md border border-border p-4 text-xs text-foreground-muted flex items-center gap-2">
          <CheckCircle2 className="size-4 text-emerald-500 shrink-0" />
          <span>No financial stress warnings match the current filter.</span>
        </div>
      ) : (
        <div className="space-y-2.5">
          {warnings.map((w) => (
            <div key={w.id} className="rounded-md border border-border p-3.5 text-xs space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-foreground">
                  <ShieldAlert className="size-4 text-amber-500" />
                  <span>{w.signal_code.replace(/_/g, ' ')}</span>
                  <Badge variant={SEV_BADGE[w.severity]}>{w.severity}</Badge>
                  <Badge variant={STATUS_BADGE[w.status]}>{w.status}</Badge>
                </div>
                <span className="text-foreground-muted">
                  Window: {w.window_start} → {w.window_end}
                </span>
              </div>
              <p className="text-foreground">{w.explanation}</p>
              <div className="flex flex-wrap items-center justify-between gap-2 text-foreground-muted">
                <span>
                  Observed: <strong>{w.observed_value ?? 'N/A'}</strong> | Baseline:{' '}
                  <strong>{w.baseline_value ?? 'N/A'}</strong> ({w.unit})
                </span>
                <div className="flex flex-wrap gap-1.5">
                  <Button size="sm" variant="outline" onClick={() => handleViewHistory(w.id)}>
                    <History className="size-3.5 mr-1" />
                    History
                  </Button>
                  {w.status === 'ACTIVE' && (
                    <Button size="sm" variant="outline" onClick={() => handleAcknowledge(w.id)}>
                      Acknowledge
                    </Button>
                  )}
                  {isReviewer && w.status !== 'RESOLVED' && (
                    <Button size="sm" variant="outline" onClick={() => handleResolve(w.id)}>
                      Resolve
                    </Button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {historyFor && (
        <div className="rounded-md border border-primary/30 p-3 text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-foreground">Warning Lifecycle History</span>
            <Button size="sm" variant="outline" onClick={() => setHistoryFor(null)}>
              Close
            </Button>
          </div>
          <div className="space-y-1.5">
            {historyFor.events.map((ev) => (
              <div key={ev.id} className="border-t border-border pt-1.5 flex flex-wrap justify-between gap-2">
                <span>
                  <strong>{ev.event_type}</strong> ({ev.previous_status ?? '—'} → {ev.new_status}, {ev.new_severity}):{' '}
                  {ev.note}
                </span>
                <span className="text-foreground-muted">{new Date(ev.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {notifications.length > 0 && (
        <div className="rounded-md border border-border p-3 text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-foreground flex items-center gap-1.5">
              <Bell className="size-3.5 text-primary" />
              In-App Notifications ({notifications.filter((n) => !n.is_read).length} unread)
            </span>
          </div>
          <div className="space-y-1.5">
            {notifications.slice(0, 5).map((n) => (
              <div
                key={n.id}
                className={`border-t border-border pt-1.5 flex flex-wrap items-center justify-between gap-2 ${
                  n.is_read ? 'opacity-70' : ''
                }`}
              >
                <div className="min-w-0">
                  <span className="font-semibold text-foreground">{n.title}: </span>
                  <span className="text-foreground-muted">{n.preview_message}</span>
                </div>
                {!n.is_read ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleMarkNotificationRead(n.id)}
                  >
                    Mark read
                  </Button>
                ) : (
                  <span className="text-[11px] text-foreground-muted">Read</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-md bg-surface-muted/60 p-2.5 text-[11px] text-foreground-muted flex items-start gap-2">
        <Info className="size-3.5 mt-0.5 shrink-0" />
        <span>
          {summary?.informational_disclaimer ??
            'Financial stress warnings are informational indicators derived from observed records and provisional policy thresholds. They are NOT credit rejections or predictions.'}
        </span>
      </div>
    </Card>
  );
}
