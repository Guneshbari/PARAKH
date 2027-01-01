'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Users,
  TrendingUp,
  Activity,
  CheckCircle2,
  AlertCircle,
  ShieldCheck,
  Search,
  Printer,
  UserCheck,
  Sparkles,
  Info,
  X,
  Send,
  Loader2,
  ExternalLink,
} from 'lucide-react';
import { parseUtcDate } from '@/lib/utils';
import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { PageTransition } from '@/components/motion/PageTransition';
import { MetricCard } from '@/components/shared/MetricCard';
import { StatusBadge } from '@/components/shared/StatusBadge';
import { RiskBadge } from '@/components/shared/RiskBadge';
import { useTheme } from '@/components/theme/ThemeProvider';
import { useAuth } from '@/components/auth/AuthContext';
import {
  api,
  reverseAdaptReviewAction,
  adaptApplication,
  type AdaptedPortfolioAnalytics,
} from '@parakh/api';
import { formatCurrency } from '@/lib/utils';
import type { CreditApplication, ReviewActionType, OperationalAlert } from '@parakh/types';

type DashboardQueueItem = CreditApplication & {
  applicantName: string;
  sectorTag: string;
  triggerReason: string;
};

export default function AdminDashboardPage() {
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  const { user } = useAuth();

  const [isLoading, setIsLoading] = useState(true);
  const [portfolio, setPortfolio] = useState<AdaptedPortfolioAnalytics | null>(null);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<OperationalAlert[]>([]);
  const [alertsLoading, setAlertsLoading] = useState(true);
  const [alertsError, setAlertsError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  // Interactive review modal/drawer state
  const [selectedCase, setSelectedCase] = useState<DashboardQueueItem | null>(null);
  const [reviewAction, setReviewAction] =
    useState<ReviewActionType>('MANUAL_REVIEW');
  const [reviewNotes, setReviewNotes] = useState('');
  const [reviewSuccess, setReviewSuccess] = useState(false);
  const [activeQueue, setActiveQueue] = useState<DashboardQueueItem[]>([]);

  const totalEvaluated = portfolio?.totalEvaluated ?? 0;
  const avgScore = portfolio?.averageScore !== null && portfolio?.averageScore !== undefined ? portfolio.averageScore : null;
  const avgRiskDifficulty = portfolio?.averageRiskDifficulty !== null && portfolio?.averageRiskDifficulty !== undefined ? portfolio.averageRiskDifficulty : null;
  const completionRate = portfolio?.assessmentCompletionRate ?? 0;
  const riskDist = portfolio?.riskDistribution ?? { lowerRiskCount: 0, moderateRiskCount: 0, higherRiskCount: 0, manualReviewCount: 0 };
  const totalAssessed = riskDist.lowerRiskCount + riskDist.moderateRiskCount + riskDist.higherRiskCount + riskDist.manualReviewCount;
  const pipelineStages = portfolio?.pipelineStages ?? [];
  const scoreBuckets = portfolio?.scoreDistribution ?? [];
  const monthlyVolume = portfolio?.monthlyVolume ?? [];

  // Filter priority queue
  const filteredQueue = activeQueue.filter((item) => {
    const matchesSearch =
      item.id.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.applicantName.toLowerCase().includes(searchQuery.toLowerCase()) ||
      item.purpose.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (item.triggerReason && item.triggerReason.toLowerCase().includes(searchQuery.toLowerCase()));

    const matchesFilter =
      statusFilter === 'ALL' ||
      (statusFilter === 'REVIEW' && item.status === 'MANUAL_REVIEW_REQUIRED') ||
      (statusFilter === 'VALIDATION' && item.status === 'DATA_VALIDATION');

    return matchesSearch && matchesFilter;
  });

  const loadDashboardData = async () => {
    setIsLoading(true);
    setPortfolioError(null);

    try {
      const analyticsData = await api.getPortfolioAnalyticsAdapted();
      setPortfolio(analyticsData);
    } catch (err: unknown) {
      console.warn('Portfolio analytics fetch error:', err);
      setPortfolioError(err instanceof Error ? err.message : 'Failed to fetch portfolio analytics from database');
    }

    setAlertsLoading(true);
    setAlertsError(null);
    try {
      const activeAlerts = await api.getOperationalAlerts({ status: 'OPEN' });
      setAlerts(activeAlerts || []);
    } catch (err: unknown) {
      console.warn('Operational alerts fetch error:', err);
      setAlertsError(err instanceof Error ? err.message : 'Failed to fetch operational alerts from database');
      setAlerts([]);
    } finally {
      setAlertsLoading(false);
    }

    try {
      const rawApps = await api.getApplications();
      if (rawApps && rawApps.length > 0) {
        const mappedQueue = rawApps.map((app) => {
          const adapted = adaptApplication(app);
          return {
            ...adapted,
            applicantName: `Applicant ${app.applicant_profile_id ? app.applicant_profile_id.slice(0, 8) : app.id.slice(0, 8)}`,
            sectorTag: adapted.purpose?.toLowerCase().includes('equipment') ? 'Micro-enterprise' : 'Urban Gig Delivery',
            triggerReason:
              app.status === 'MANUAL_REVIEW'
                ? 'Alternative cashflow volatility requires reviewer sign-off'
                : app.status === 'UNDER_REVIEW'
                ? 'Inflow signals currently under aggregation'
                : 'Standard credit risk evaluation',
          };
        });
        setActiveQueue(mappedQueue);
      } else {
        setActiveQueue([]);
      }
    } catch (err) {
      console.warn('Could not load applications for review queue:', err);
      setActiveQueue([]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const analyticsData = await api.getPortfolioAnalyticsAdapted();
        if (!cancelled) {
          setPortfolio(analyticsData);
          setPortfolioError(null);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          console.warn('Portfolio analytics fetch error:', err);
          setPortfolioError(err instanceof Error ? err.message : 'Failed to fetch portfolio analytics from database');
        }
      }

      try {
        const activeAlerts = await api.getOperationalAlerts({ status: 'OPEN' });
        if (!cancelled) {
          setAlerts(activeAlerts || []);
          setAlertsError(null);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          console.warn('Operational alerts fetch error:', err);
          setAlertsError(err instanceof Error ? err.message : 'Failed to fetch operational alerts from database');
          setAlerts([]);
        }
      } finally {
        if (!cancelled) setAlertsLoading(false);
      }

      try {
        const rawApps = await api.getApplications();
        if (cancelled) return;
        if (rawApps && rawApps.length > 0) {
          const mappedQueue = rawApps.map((app) => {
            const adapted = adaptApplication(app);
            return {
              ...adapted,
              applicantName: `Applicant ${app.applicant_profile_id ? app.applicant_profile_id.slice(0, 8) : app.id.slice(0, 8)}`,
              sectorTag: adapted.purpose?.toLowerCase().includes('equipment') ? 'Micro-enterprise' : 'Urban Gig Delivery',
              triggerReason:
                app.status === 'MANUAL_REVIEW'
                  ? 'Alternative cashflow volatility requires reviewer sign-off'
                  : app.status === 'UNDER_REVIEW'
                  ? 'Inflow signals currently under aggregation'
                  : 'Standard credit risk evaluation',
            };
          });
          setActiveQueue(mappedQueue);
        } else {
          setActiveQueue([]);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          console.warn('Could not load applications for review queue:', err);
          setActiveQueue([]);
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      await api.acknowledgeOperationalAlert(alertId);
      setAlerts((prev) => prev.filter((a) => a.id !== alertId));
    } catch (err) {
      console.warn('Failed to acknowledge alert:', err);
    }
  };

  const handleResolveAlert = async (alertId: string) => {
    try {
      await api.resolveOperationalAlert(alertId);
      setAlerts((prev) => prev.filter((a) => a.id !== alertId));
    } catch (err) {
      console.warn('Failed to resolve alert:', err);
    }
  };

  const handleOpenReview = (item: (typeof activeQueue)[0]) => {
    setSelectedCase(item);
    setReviewNotes(item.review?.decisionNotes || '');
    setReviewAction(item.review?.action || 'MANUAL_REVIEW');
    setReviewSuccess(false);
    setReviewError(null);
  };

  const handleRecordReviewOutcome = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase) return;

    if (reviewNotes.trim().length > 0 && reviewNotes.trim().length < 10) {
      setReviewError('Reviewer decision notes must contain at least 10 characters.');
      return;
    }

    try {
      setIsSubmitting(true);
      setReviewError(null);
      const outcome = reverseAdaptReviewAction(reviewAction);
      const reviewerId = user?.id || '00000000-0000-0000-0000-000000000000';

      await api.createReview(selectedCase.id, {
        reviewer_id: reviewerId,
        outcome: outcome,
        notes: reviewNotes || 'Credit reviewer notes recorded.',
      });

      if (reviewAction === 'RECORD_OUTCOME') {
        try {
          await api.updateApplicationStatus(selectedCase.id, 'COMPLETED');
        } catch {
          // ignore transition error if already completed
        }
      }

      await loadDashboardData();

      setReviewSuccess(true);
      setTimeout(() => {
        setSelectedCase(null);
        setReviewSuccess(false);
      }, 1500);
    } catch (err: unknown) {
      console.error('Failed to submit review:', err);
      setReviewError(err instanceof Error ? err.message : 'Failed to submit review to backend.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const chartBarColor = isDark ? '#FFFFFF' : '#472393';
  const chartLineColor = isDark ? '#A1A1AA' : '#9B7DE3';
  const chartGridColor = isDark ? 'rgba(255,255,255,0.06)' : 'rgba(15,23,42,0.06)';
  const chartAxisColor = isDark ? '#71717A' : '#94A3B8';

  return (
    <PageTransition className="space-y-6 sm:space-y-8 w-full pb-16">
      {/* 1. TOP HEADER & OPERATIONAL STATUS */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-border">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
              Credit Review Dashboard
            </h1>
          </div>
          <p className="text-sm sm:text-base text-foreground-secondary">
            Portfolio alternative credit intelligence, cyclical income volatility monitoring, and priority human-in-the-loop review queue.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => window.print()}
            className="rounded-full gap-1.5 text-xs sm:text-sm text-foreground-secondary hover:text-foreground"
          >
            <Printer className="size-3.5" /> Print Summary
          </Button>

          <a href="#review-queue">
            <Button
              variant="default"
              size="sm"
              className="rounded-full gap-1.5 text-xs sm:text-sm font-semibold shadow-xs cursor-pointer"
            >
              <UserCheck className="size-3.5" />
              <span>Review Queue ({activeQueue.filter(q => q.status === 'MANUAL_REVIEW_REQUIRED' || q.status === 'DATA_VALIDATION').length} Pending)</span>
            </Button>
          </a>
        </div>
      </div>

      {/* ERROR BANNER IF API FAILED */}
      {portfolioError && (
        <div className="p-3.5 rounded-2xl bg-destructive/10 border border-destructive/20 text-xs text-destructive flex items-center justify-between gap-3">
          <span>Failed to load live portfolio analytics: {portfolioError}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={loadDashboardData}
            className="text-xs h-8 rounded-full shrink-0"
          >
            Retry
          </Button>
        </div>
      )}

      {/* 2. PORTFOLIO HIGH-LEVEL KPIS (NO AUTOMATED LOAN APPROVAL RATES) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Evaluated Applicants"
          value={totalEvaluated}
          pillLabel={portfolio?.totalApplicants ? `${portfolio.totalApplicants} profiles` : 'Active'}
          pillVariant="secondary"
          subtext="Informal & gig economy applicants"
          icon={Users}
        />

        <MetricCard
          title="Portfolio Average Score"
          value={avgScore}
          emptyText="—"
          suffix={avgScore !== null ? ' / 850' : ''}
          pillLabel={avgScore !== null ? 'Calibrated' : 'UNRATED'}
          pillVariant="secondary"
          subtext={avgScore !== null ? 'Alternative volatility scoring engine' : 'No assessed applications in portfolio'}
          icon={TrendingUp}
        />

        <MetricCard
          title="Avg. Repayment Difficulty"
          value={avgRiskDifficulty}
          emptyText="—"
          suffix={avgRiskDifficulty !== null ? '%' : ''}
          pillLabel={avgRiskDifficulty !== null ? 'Risk Rate' : 'UNRATED'}
          pillVariant="secondary"
          subtext={avgRiskDifficulty !== null ? 'Estimated repayment stress indicator' : 'No assessed applications in portfolio'}
          icon={Activity}
        />

        <MetricCard
          title="Assessment Completion Rate"
          value={completionRate}
          suffix="%"
          pillLabel={`${portfolio?.completedApplications ?? 0} Completed`}
          pillVariant="mint"
          subtext="Digital intake to synthesis conversion"
          icon={CheckCircle2}
        />
      </div>

      {/* 3. OPERATIONAL REVIEW ALERTS */}
      <div className="space-y-3">
        {alertsLoading ? (
          <div className="p-4 rounded-2xl bg-surface border border-border shadow-card flex items-center gap-3">
            <div className="size-8 rounded-xl bg-surface-highlight border border-border flex items-center justify-center shrink-0 animate-pulse">
              <AlertCircle className="size-4 opacity-50" />
            </div>
            <div className="space-y-1">
              <div className="h-4 w-48 bg-surface-highlight rounded animate-pulse" />
              <div className="h-3 w-80 bg-surface-highlight rounded animate-pulse" />
            </div>
          </div>
        ) : alertsError ? (
          <div className="p-4 rounded-2xl bg-surface border border-rose-500/20 shadow-card flex items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="size-8 rounded-xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center shrink-0 text-rose-500">
                <AlertCircle className="size-4" />
              </div>
              <div className="space-y-0.5">
                <h4 className="text-sm font-semibold text-rose-500">Operational Alerts Unavailable</h4>
                <p className="text-xs sm:text-sm text-foreground-secondary">
                  Failed to synchronize operational alerts: {alertsError}
                </p>
              </div>
            </div>
          </div>
        ) : alerts.length === 0 ? (
          <div className="p-4 rounded-2xl bg-surface border border-border shadow-card flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="size-8 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center shrink-0 text-emerald-500">
                <CheckCircle2 className="size-4" />
              </div>
              <div>
                <h4 className="text-sm font-semibold text-foreground">Operational Status Normal</h4>
                <p className="text-xs sm:text-sm text-foreground-secondary">
                  No active operational alerts or manual-review pipeline exceptions detected.
                </p>
              </div>
            </div>
          </div>
        ) : (
          alerts.map((alert) => {
            const isCritical = alert.severity === 'CRITICAL';
            const isWarning = alert.severity === 'WARNING';

            const severityBorder = isCritical
              ? 'border-rose-500/30'
              : isWarning
              ? 'border-amber-500/30'
              : 'border-border';

            const severityIconColor = isCritical
              ? 'text-rose-500 bg-rose-500/10 border-rose-500/20'
              : isWarning
              ? 'text-amber-500 bg-amber-500/10 border-amber-500/20'
              : 'text-sky-500 bg-sky-500/10 border-sky-500/20';

            const severityBadge = isCritical
              ? 'bg-rose-500/10 text-rose-500 border-rose-500/20'
              : isWarning
              ? 'bg-amber-500/10 text-amber-500 border-amber-500/20'
              : 'bg-sky-500/10 text-sky-500 border-sky-500/20';

            const formattedTime = alert.createdAt
              ? parseUtcDate(alert.createdAt).toLocaleString(undefined, {
                  month: 'short',
                  day: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })
              : 'Just now';

            return (
              <div
                key={alert.id}
                className={`p-4 rounded-2xl bg-surface border shadow-card flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 ${severityBorder}`}
              >
                <div className="flex items-start gap-3">
                  <div
                    className={`size-8 rounded-xl border flex items-center justify-center shrink-0 mt-0.5 ${severityIconColor}`}
                  >
                    <AlertCircle className="size-4" />
                  </div>
                  <div className="space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h4 className="text-sm font-semibold text-foreground">{alert.title}</h4>
                      <Badge variant="outline" className="text-xs py-0.5 px-2 uppercase font-mono">
                        {alert.alertType.replace(/_/g, ' ')}
                      </Badge>
                      <Badge variant="outline" className={`text-xs py-0.5 px-2 uppercase font-mono ${severityBadge}`}>
                        {alert.severity}
                      </Badge>
                    </div>
                    <p className="text-xs sm:text-sm text-foreground-secondary leading-relaxed">
                      {alert.message}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0 self-end sm:self-center">
                  {alert.applicationId && (
                    <Link
                      href={`/admin/applications/${alert.applicationId}`}
                      className="text-xs font-medium text-primary hover:underline flex items-center gap-1"
                    >
                      View Case <ExternalLink className="size-3" />
                    </Link>
                  )}
                  <button
                    onClick={() => handleAcknowledgeAlert(alert.id)}
                    className="text-xs font-medium text-foreground-secondary hover:text-foreground border border-border px-2 py-1 rounded-lg hover:bg-surface-highlight transition-colors"
                  >
                    Acknowledge
                  </button>
                  <button
                    onClick={() => handleResolveAlert(alert.id)}
                    className="text-xs font-medium text-emerald-600 dark:text-emerald-400 hover:bg-emerald-500/10 border border-emerald-500/30 px-2 py-1 rounded-lg transition-colors"
                  >
                    Resolve
                  </button>
                  <span className="text-xs font-mono text-foreground-secondary">
                    {formattedTime}
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* 4. RISK DISTRIBUTION & EVALUATION PIPELINE FUNNEL */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Approved Risk Level Distribution */}
        <Card className="p-6 bg-surface border-border space-y-5">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <div>
              <h3 className="text-sm sm:text-base font-semibold text-foreground flex items-center gap-2">
                <ShieldCheck className="size-4 text-foreground-secondary" />
                Portfolio Risk Tier Distribution
              </h3>
              <p className="text-xs sm:text-sm text-foreground-secondary">
                Categorized by approved CREDORA alternative risk classifications.
              </p>
            </div>
            <span className="text-xs sm:text-sm font-mono text-foreground-secondary">
              {totalAssessed.toLocaleString()} Assessed
            </span>
          </div>

          {totalAssessed === 0 ? (
            <div className="py-8 text-center text-sm text-foreground-secondary">
              No credit assessments generated yet. Risk tiers will populate upon assessment execution.
            </div>
          ) : (
            <>
              {/* Segmented Progress Bar */}
              <div className="w-full h-2.5 rounded-full bg-surface-highlight overflow-hidden flex">
                <div
                  style={{ width: `${(riskDist.lowerRiskCount / totalAssessed) * 100}%` }}
                  className="bg-foreground h-full"
                  title="LOWER ESTIMATED RISK"
                />
                <div
                  style={{ width: `${(riskDist.moderateRiskCount / totalAssessed) * 100}%` }}
                  className="bg-foreground-secondary h-full opacity-70"
                  title="MODERATE ESTIMATED RISK"
                />
                <div
                  style={{ width: `${(riskDist.higherRiskCount / totalAssessed) * 100}%` }}
                  className="bg-foreground-muted h-full opacity-50"
                  title="HIGHER ESTIMATED RISK"
                />
                <div
                  style={{ width: `${(riskDist.manualReviewCount / totalAssessed) * 100}%` }}
                  className="bg-foreground-muted h-full opacity-30"
                  title="INSUFFICIENT EVIDENCE / MANUAL REVIEW"
                />
              </div>

              {/* Breakdown Rows */}
              <div className="space-y-2.5 pt-1 text-xs sm:text-sm">
                <div className="flex items-center justify-between p-2.5 rounded-xl bg-surface-highlight/40 border border-border">
                  <div className="flex items-center gap-2.5">
                    <span className="size-2 rounded-full bg-foreground" />
                    <span className="font-semibold text-foreground">LOWER ESTIMATED RISK</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-foreground-secondary">
                      {riskDist.lowerRiskCount.toLocaleString()}
                    </span>
                    <span className="font-mono font-semibold text-foreground w-12 text-right">
                      {((riskDist.lowerRiskCount / totalAssessed) * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between p-2.5 rounded-xl bg-surface-highlight/40 border border-border">
                  <div className="flex items-center gap-2.5">
                    <span className="size-2 rounded-full bg-foreground-secondary opacity-70" />
                    <span className="font-semibold text-foreground">MODERATE ESTIMATED RISK</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-foreground-secondary">
                      {riskDist.moderateRiskCount.toLocaleString()}
                    </span>
                    <span className="font-mono font-semibold text-foreground-secondary w-12 text-right">
                      {((riskDist.moderateRiskCount / totalAssessed) * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between p-2.5 rounded-xl bg-surface-highlight/40 border border-border">
                  <div className="flex items-center gap-2.5">
                    <span className="size-2 rounded-full bg-foreground-muted opacity-50" />
                    <span className="font-semibold text-foreground">HIGHER ESTIMATED RISK</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-foreground-secondary">
                      {riskDist.higherRiskCount.toLocaleString()}
                    </span>
                    <span className="font-mono font-semibold text-foreground-secondary w-12 text-right">
                      {((riskDist.higherRiskCount / totalAssessed) * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between p-2.5 rounded-xl bg-surface-highlight/40 border border-border">
                  <div className="flex items-center gap-2.5">
                    <span className="size-2 rounded-full bg-foreground-muted opacity-30" />
                    <span className="font-semibold text-foreground">INSUFFICIENT EVIDENCE / MANUAL REVIEW</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-foreground-secondary">
                      {riskDist.manualReviewCount.toLocaleString()}
                    </span>
                    <span className="font-mono font-semibold text-foreground-secondary w-12 text-right">
                      {((riskDist.manualReviewCount / totalAssessed) * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>
              </div>
            </>
          )}
        </Card>

        {/* Right: Application Pipeline Funnel */}
        <Card className="p-6 bg-surface border-border space-y-5">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <div>
              <h3 className="text-sm sm:text-base font-semibold text-foreground flex items-center gap-2">
                <Activity className="size-4 text-foreground-secondary" />
                Evaluation Pipeline & Throughput
              </h3>
              <p className="text-xs sm:text-sm text-foreground-secondary">
                Lifecycle progression from intake registration to underwriting queue.
              </p>
            </div>
            <Badge variant="outline" className="text-xs font-mono">
              {totalEvaluated > 0 ? `${completionRate}% Synthesized` : 'Pipeline Ready'}
            </Badge>
          </div>

          <div className="space-y-4 pt-1">
            {pipelineStages.map((stage, idx) => {
              const percentage = totalEvaluated > 0 ? ((stage.count / totalEvaluated) * 100).toFixed(1) : '0.0';
              return (
                <div key={stage.id} className="space-y-1.5">
                  <div className="flex justify-between items-center text-xs sm:text-sm">
                    <span className="font-semibold text-foreground flex items-center gap-2">
                      <span className="font-mono text-foreground-secondary text-xs">0{idx + 1}</span>
                      {stage.name}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-foreground">
                        {stage.count.toLocaleString()}
                      </span>
                      <span className="text-foreground-secondary font-mono text-xs">({percentage}%)</span>
                    </div>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-surface-highlight overflow-hidden">
                    <div
                      style={{ width: `${Math.min(100, Math.max(0, Number(percentage)))}%` }}
                      className="h-full rounded-full bg-foreground transition-all duration-500"
                    />
                  </div>
                  <span className="text-xs text-foreground-secondary block pl-5">{stage.subtext}</span>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      {/* 5. VISUAL ANALYTICS: MONTHLY INTAKE & SCORE STABILITY */}
      <Card className="p-6 bg-surface border-border space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-border">
          <div>
            <h3 className="text-sm sm:text-base font-semibold text-foreground flex items-center gap-2">
              <TrendingUp className="size-4 text-foreground-secondary" />
              Monthly Volume & Score Stability Trend (6 Months)
            </h3>
            <p className="text-xs sm:text-sm text-foreground-secondary">
              Compares applicant volume growth against alternative score resilience across seasonal cycles.
            </p>
          </div>

          <div className="flex items-center gap-4 text-xs sm:text-sm">
            <span className="flex items-center gap-1.5 text-foreground-secondary">
              <span className="size-2.5 rounded-sm bg-foreground" /> Volume
            </span>
            <span className="flex items-center gap-1.5 text-foreground-secondary">
              <span className="size-2 rounded-full bg-foreground-secondary" /> Avg Score
            </span>
          </div>
        </div>

        <div className="h-64 w-full min-w-0 pt-2">
          {monthlyVolume.length === 0 || monthlyVolume.every((m) => m.count === 0) ? (
            <div className="h-full flex items-center justify-center text-sm text-foreground-secondary">
              No application intake recorded in recent months.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={monthlyVolume}
                margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={chartGridColor} />
                <XAxis
                  dataKey="month"
                  stroke={chartAxisColor}
                  fontSize={12}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="left"
                  stroke={chartAxisColor}
                  fontSize={12}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke={chartAxisColor}
                  fontSize={12}
                  tickLine={false}
                  domain={[300, 850]}
                />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-surface p-3 rounded-xl border border-border shadow-xl text-xs sm:text-sm space-y-1 text-foreground">
                          <span className="font-semibold text-foreground block">{label}</span>
                          <span className="font-mono block text-foreground-secondary">
                            Intake: {payload[0]?.value} evaluations
                          </span>
                          <span className="font-mono block text-foreground font-semibold">
                            Average Score: {payload[1]?.value ? `${payload[1].value} / 850` : 'N/A'}
                          </span>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Bar
                  yAxisId="left"
                  dataKey="count"
                  fill={chartBarColor}
                  opacity={0.8}
                  radius={[4, 4, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="avgScore"
                  stroke={chartLineColor}
                  strokeWidth={2}
                  dot={{ r: 3.5, fill: chartLineColor }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          )}
        </div>
      </Card>

      {/* 6. SECTOR VOLATILITY & SCORE BUCKETS (TWO COLUMNS) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Sector Volatility & ML Pipeline Active Status */}
        <Card className="p-4 sm:p-6 bg-surface border-border space-y-4 min-w-0">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <div>
              <h3 className="text-sm sm:text-base font-semibold text-foreground flex items-center gap-2">
                <Sparkles className="size-4 text-mint" />
                Live ML Volatility Assessment Engine
              </h3>
              <p className="text-xs sm:text-sm text-foreground-secondary">
                Production volatility-aware LightGBM risk model (v1.0.0).
              </p>
            </div>
            <Badge variant="mint" className="text-xs font-mono">
              Active: v1.0.0
            </Badge>
          </div>

          <div className="p-4 rounded-2xl bg-surface-highlight/30 border border-border space-y-2 text-xs sm:text-sm">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="size-4 text-emerald-500 shrink-0" />
              <span className="font-semibold text-foreground">
                ML Assessment Pipeline Active
              </span>
            </div>
            <p className="text-foreground-secondary text-xs sm:text-sm leading-relaxed">
              Real-time alternative credit evaluations utilize the active volatility-aware LightGBM risk model (v1.0.0) with fitted TelemetryFeaturePipeline preprocessing and persisted TreeSHAP attributions.
            </p>
          </div>
        </Card>

        {/* Alternative Score Distribution Buckets */}
        <Card className="p-4 sm:p-6 bg-surface border-border space-y-4 min-w-0">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <div>
              <h3 className="text-sm sm:text-base font-semibold text-foreground flex items-center gap-2">
                <Sparkles className="size-4 opacity-75" />
                Alternative Score Distribution
              </h3>
              <p className="text-xs sm:text-sm text-foreground-secondary">
                Distribution of applicant scores across volatility-calibrated tiers.
              </p>
            </div>
            <Badge variant="outline" className="text-xs font-mono">
              {avgScore !== null ? `Mean: ${avgScore}` : 'Unassessed'}
            </Badge>
          </div>

          <div className="space-y-3 pt-1">
            {scoreBuckets.length === 0 ? (
              <div className="py-8 text-center text-sm text-foreground-secondary">
                No score histogram available. Scores will populate once applications are assessed.
              </div>
            ) : (
              scoreBuckets.map((bucket) => (
                <div
                  key={bucket.range}
                  className="p-3 rounded-2xl bg-surface-highlight/30 border border-border space-y-1.5 text-xs sm:text-sm"
                >
                  <div className="flex justify-between items-center">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-foreground">{bucket.range}</span>
                      <span className="text-foreground-secondary text-xs">• {bucket.label}</span>
                    </div>
                    <RiskBadge riskLevel={bucket.riskTier} showIcon={false} className="text-xs py-0.5 px-2" />
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="flex-1 h-1.5 rounded-full bg-surface-highlight overflow-hidden">
                      <div
                        style={{ width: `${bucket.percentage}%` }}
                        className="h-full rounded-full bg-foreground"
                      />
                    </div>
                    <span className="font-mono font-semibold text-foreground-secondary w-16 text-right">
                      {bucket.count.toLocaleString()} ({bucket.percentage}%)
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* 7. PRIORITY UNDERWRITER REVIEW QUEUE */}
      <Card id="review-queue" className="p-6 bg-surface border-border space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-border">
          <div className="space-y-0.5">
            <h2 className="text-base sm:text-lg font-semibold text-foreground flex items-center gap-2">
              <UserCheck className="size-4 text-foreground-secondary" />
              Priority Credit Review Queue
            </h2>
            <p className="text-xs sm:text-sm text-foreground-secondary">
              Cases flagged for human credit reviewer scrutiny due to non-standard volatility, seasonal weather, or single-platform concentration.
            </p>
          </div>

          {/* Search & Filter */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative w-full sm:w-56">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-3.5 text-foreground-secondary" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search queue..."
                className="pl-9 h-8 text-xs sm:text-sm rounded-full bg-surface border-border text-foreground placeholder:text-foreground-muted"
              />
            </div>

            <div className="flex items-center gap-1 bg-surface-highlight p-1 rounded-full border border-border">
              {[
                { id: 'ALL', label: 'All Cases' },
                { id: 'REVIEW', label: 'Manual Review' },
                { id: 'VALIDATION', label: 'Data Validation' },
              ].map((f) => (
                <button
                  key={f.id}
                  onClick={() => setStatusFilter(f.id)}
                  className={`px-3 py-1 rounded-full text-xs sm:text-sm font-medium cursor-pointer transition-all ${
                    statusFilter === f.id
                      ? 'bg-[#472393] text-white font-semibold shadow-xs dark:bg-foreground dark:text-background'
                      : 'text-foreground-secondary hover:text-[#472393] hover:bg-[#F5F1FF] dark:hover:text-foreground dark:hover:bg-transparent'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Queue Table */}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-left text-xs sm:text-sm">
            <thead className="bg-surface-highlight/40 border-b border-border text-foreground-secondary font-semibold uppercase tracking-wider text-xs">
              <tr>
                <th className="py-3 px-4">Application ID</th>
                <th className="py-3 px-4">Applicant & Sector</th>
                <th className="py-3 px-4">Requested Capital</th>
                <th className="py-3 px-4">Review Trigger</th>
                <th className="py-3 px-4">Status & Risk</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-foreground-secondary text-sm">
                    <Loader2 className="size-5 animate-spin mx-auto mb-2 text-foreground" />
                    <span>Loading priority review queue from backend...</span>
                  </td>
                </tr>
              ) : filteredQueue.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-foreground-secondary text-sm">
                    No credit dossiers currently match the selected queue filter.
                  </td>
                </tr>
              ) : (
                filteredQueue.map((item) => (
                  <tr key={item.id} className="hover:bg-surface-highlight/30 transition-colors group">
                    <td className="py-3.5 px-4 font-mono font-semibold text-foreground">
                      {item.id}
                    </td>

                    <td className="py-3.5 px-4">
                      <div className="space-y-0.5">
                        <span className="text-sm font-semibold text-foreground block">{item.applicantName}</span>
                        <span className="text-xs text-foreground-secondary">{item.sectorTag}</span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4">
                      <div className="space-y-0.5">
                        <span className="font-mono text-sm font-semibold text-foreground block">
                          {formatCurrency(item.requestedAmount)}
                        </span>
                        <span className="text-xs text-foreground-secondary">{item.purpose}</span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4 max-w-xs">
                      <span className="text-foreground-secondary text-xs sm:text-sm block truncate" title={item.triggerReason}>
                        {item.triggerReason}
                      </span>
                    </td>

                    <td className="py-3.5 px-4">
                      <div className="space-y-1">
                        <StatusBadge status={item.status} />
                        {item.assessment && (
                          <div>
                            <RiskBadge
                              riskLevel={item.assessment.riskLevel}
                              showIcon={false}
                              className="text-xs py-0.5 px-2"
                            />
                          </div>
                        )}
                      </div>
                    </td>

                    <td className="py-3.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link href={`/admin/applications/${item.id}`}>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="rounded-full text-xs sm:text-sm h-8 px-3 text-foreground-secondary hover:text-foreground"
                          >
                            Dossier
                          </Button>
                        </Link>

                        <Button
                          variant="default"
                          size="sm"
                          onClick={() => handleOpenReview(item)}
                          className="rounded-full text-xs sm:text-sm h-8 px-3.5 font-semibold shadow-xs cursor-pointer"
                        >
                          Review
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* 8. INTERACTIVE HUMAN-IN-THE-LOOP REVIEW MODAL */}
      {selectedCase && (
        <div className="fixed inset-0 z-50 bg-background/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-surface border border-border rounded-2xl max-w-xl w-full p-6 sm:p-7 shadow-2xl space-y-5 animate-in fade-in zoom-in-95 duration-200">
            <div className="flex items-start justify-between pb-3 border-b border-border">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-lg font-bold text-foreground">Reviewer Action</h3>
                  <Badge variant="outline" className="font-mono text-xs">
                    {selectedCase.id}
                  </Badge>
                </div>
                <p className="text-xs sm:text-sm text-foreground-secondary">
                  Record human-in-the-loop qualitative assessment or verification items.
                </p>
              </div>

              <button
                onClick={() => setSelectedCase(null)}
                className="text-foreground-secondary hover:text-foreground p-1 rounded-lg cursor-pointer"
              >
                <X className="size-5" />
              </button>
            </div>

            {/* Applicant Summary */}
            <div className="p-3.5 rounded-2xl bg-surface-highlight/40 border border-border space-y-1.5 text-xs sm:text-sm">
              <div className="flex justify-between">
                <span className="text-foreground-secondary">Applicant</span>
                <span className="font-semibold text-foreground">{selectedCase.applicantName}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-foreground-secondary">Requested Capital</span>
                <span className="font-mono font-semibold text-foreground">
                  {formatCurrency(selectedCase.requestedAmount)}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-foreground-secondary">Trigger / Flag</span>
                <span className="text-foreground-secondary font-medium">{selectedCase.triggerReason}</span>
              </div>
            </div>

            {/* Review Form */}
            <form onSubmit={handleRecordReviewOutcome} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs sm:text-sm font-semibold text-foreground block">
                  Reviewer Action Type
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { id: 'MANUAL_REVIEW', label: 'Manual Review' },
                    { id: 'REQUEST_VERIFICATION', label: 'Request Verify' },
                    { id: 'RECORD_OUTCOME', label: 'Record Outcome' },
                  ].map((act) => (
                    <button
                      key={act.id}
                      type="button"
                      onClick={() => setReviewAction(act.id as ReviewActionType)}
                      className={`p-2 rounded-xl text-xs sm:text-sm font-semibold border text-center transition-all cursor-pointer ${
                        reviewAction === act.id
                          ? 'border-[#472393] bg-[#472393] text-white shadow-xs dark:border-foreground dark:bg-foreground dark:text-background'
                          : 'border-border bg-surface-highlight text-foreground-secondary hover:text-[#472393] hover:border-[rgba(71,35,147,0.3)] dark:hover:text-foreground dark:hover:border-border'
                      }`}
                    >
                      {act.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs sm:text-sm font-semibold text-foreground block">
                  Reviewer Decision & Rationale Notes
                </label>
                <textarea
                  required
                  minLength={10}
                  rows={4}
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Record qualitative rationale on volatility rebound, micro-obligations, or supplementary items required..."
                  className="w-full text-sm p-3 rounded-xl bg-surface-highlight/30 border border-border text-foreground focus:outline-none focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-offset-1 focus:border-primary dark:focus:border-foreground leading-relaxed resize-none placeholder:text-foreground-muted"
                />
              </div>

              {reviewError && (
                <div className="p-3 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-sm flex items-center gap-2">
                  <AlertCircle className="size-4 shrink-0" />
                  <span>{reviewError}</span>
                </div>
              )}

              {reviewSuccess && (
                <div className="p-3 rounded-xl bg-surface-highlight border border-border text-foreground text-sm flex items-center gap-2">
                  <CheckCircle2 className="size-4 shrink-0" />
                  <span>Review outcome recorded to PostgreSQL audit ledger successfully.</span>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={isSubmitting}
                  onClick={() => setSelectedCase(null)}
                  className="rounded-full text-xs sm:text-sm h-8 text-foreground-secondary hover:text-foreground"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="default"
                  size="sm"
                  disabled={isSubmitting}
                  className="rounded-full text-xs sm:text-sm h-8 font-semibold gap-1.5 shadow-xs cursor-pointer"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2 className="size-3.5 animate-spin" /> Saving...
                    </>
                  ) : (
                    <>
                      <Send className="size-3.5" /> Save Audit Record
                    </>
                  )}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 9. UNDERWRITER GOVERNANCE & REGULATORY FOOTNOTE */}
      <div className="p-4 rounded-2xl bg-surface-highlight/30 border border-border text-xs sm:text-sm text-foreground-secondary flex items-start gap-3">
        <Info className="size-4 text-foreground-secondary shrink-0 mt-0.5" />
        <div className="space-y-0.5">
          <span className="font-semibold text-foreground block">
            Alternative Credit Review Governance Notice
          </span>
          <p>
            CREDORA functions strictly as an explainable risk evaluation intelligence engine for partner financial institutions. Credit Reviewers record qualitative review notes and verification items in adherence with institutional credit risk policy. Automated credit approval/rejection is disabled in accordance with human-in-the-loop statutory principles.
          </p>
        </div>
      </div>
    </PageTransition>
  );
}
