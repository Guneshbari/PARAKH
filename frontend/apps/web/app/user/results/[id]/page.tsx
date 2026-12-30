'use client';

import React, { use, useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  ArrowLeft,
  Share2,
  Printer,
  TrendingUp,
  RefreshCw,
  FileQuestion,
  Info,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { PageTransition } from '@/components/motion/PageTransition';
import { CreditScoreCard } from '@/components/shared/CreditScoreCard';
import { AIInsightCard } from '@/components/shared/AIInsightCard';
import { FeatureContributionCard } from '@/components/shared/FeatureContributionCard';
import { CashflowVolatilityChart, type CashflowDataPoint } from '@/components/shared/CashflowVolatilityChart';
import {
  api,
  adaptAssessment,
  ApiError,
  type BackendCreditAssessmentResponse,
} from '@parakh/api';
import type { CreditAssessmentResult } from '@parakh/types';

interface ResultPageProps {
  params: Promise<{ id: string }>;
}

export default function CreditAssessmentResultPage({ params }: ResultPageProps) {
  const { id } = use(params);
  const router = useRouter();

  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<CreditAssessmentResult | null>(null);
  const [cashflowSeries, setCashflowSeries] = useState<CashflowDataPoint[] | null>(null);

  useEffect(() => {
    if (id === 'demo') {
      router.replace('/user/results');
    }
  }, [id, router]);

  const fetchAssessment = useCallback(async () => {
    if (id === 'demo') return;
    setIsLoading(true);
    setError(null);

    try {
      let rawAssessment: BackendCreditAssessmentResponse | null = null;

      // 1. Primary: Fetch durable persisted assessment from backend API
      try {
        rawAssessment = await api.getLatestAssessmentByApplication(id);
      } catch (err: unknown) {
        if (err instanceof ApiError && err.status === 404) {
          // Try querying directly by assessment UUID
          try {
            rawAssessment = await api.getAssessmentById(id);
          } catch {
            rawAssessment = null;
          }
        } else {
          // If network error, attempt fallback to navigation session cache if available
          if (typeof window !== 'undefined' && window.sessionStorage) {
            try {
              const cached = window.sessionStorage.getItem(`parakh_assessment_${id}`);
              if (cached) {
                rawAssessment = JSON.parse(cached);
              }
            } catch {}
          }
          if (!rawAssessment) {
            throw err;
          }
        }
      }

      // 2. Non-authoritative fallback to session cache only if not retrieved from API
      if (!rawAssessment && typeof window !== 'undefined' && window.sessionStorage) {
        try {
          const cached = window.sessionStorage.getItem(`parakh_assessment_${id}`);
          if (cached) {
            rawAssessment = JSON.parse(cached);
          }
        } catch {}
      }

      if (!rawAssessment) {
        setError('Assessment record not found');
        return;
      }

      const adapted = adaptAssessment(rawAssessment);
      setAssessment(adapted);

      // 3. Fetch real telemetry series if available to populate verified inflow rhythm curve
      try {
        const appId = rawAssessment.application_id || id;
        const signals = await api.getFinancialSignals(appId);
        if (signals && signals.length > 0) {
          const latestSig = signals[signals.length - 1];
          const ts = latestSig.telemetry_series;
          if (ts && Array.isArray(ts.weekly_payouts) && ts.weekly_payouts.length > 0) {
            const weeklyObligation = Math.round(Number(latestSig.existing_obligation || 0) / 4);
            const pts: CashflowDataPoint[] = ts.weekly_payouts.map((p: Record<string, unknown>, idx: number) => ({
              week: `W${String(p.cycle_index ?? idx + 1)}`,
              inflow: Number(p.net_amount || 0),
              obligations: weeklyObligation,
            }));
            setCashflowSeries(pts);
          }
        }
      } catch {
        // Non-blocking for assessment dossier
      }
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.userMessage : 'Failed to retrieve assessment dossier.';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [id]);

  useEffect(() => {
    if (id === 'demo') return;
    let cancelled = false;
    async function load() {
      try {
        let rawAssessment: BackendCreditAssessmentResponse | null = null;
        try {
          rawAssessment = await api.getLatestAssessmentByApplication(id);
        } catch (err: unknown) {
          if (err instanceof ApiError && err.status === 404) {
            try {
              rawAssessment = await api.getAssessmentById(id);
            } catch {
              rawAssessment = null;
            }
          } else {
            if (typeof window !== 'undefined' && window.sessionStorage) {
              try {
                const cached = window.sessionStorage.getItem(`parakh_assessment_${id}`);
                if (cached) rawAssessment = JSON.parse(cached) as BackendCreditAssessmentResponse;
              } catch {}
            }
            if (!rawAssessment) throw err;
          }
        }
        if (!rawAssessment && typeof window !== 'undefined' && window.sessionStorage) {
          try {
            const cached = window.sessionStorage.getItem(`parakh_assessment_${id}`);
            if (cached) rawAssessment = JSON.parse(cached) as BackendCreditAssessmentResponse;
          } catch {}
        }
        if (cancelled) return;
        if (!rawAssessment) {
          setError('Assessment record not found');
          return;
        }
        const adapted = adaptAssessment(rawAssessment);
        setAssessment(adapted);
        setError(null);
        try {
          const appId = rawAssessment.application_id || id;
          const signals = await api.getFinancialSignals(appId);
          if (!cancelled && signals && signals.length > 0) {
            const latestSig = signals[signals.length - 1];
            const ts = latestSig.telemetry_series;
            if (ts && Array.isArray(ts.weekly_payouts) && ts.weekly_payouts.length > 0) {
              const weeklyObligation = Math.round(Number(latestSig.existing_obligation || 0) / 4);
              const pts: CashflowDataPoint[] = ts.weekly_payouts.map((p: Record<string, unknown>, idx: number) => ({
                week: `W${String(p.cycle_index ?? idx + 1)}`,
                inflow: Number(p.net_amount || 0),
                obligations: weeklyObligation,
              }));
              setCashflowSeries(pts);
            }
          }
        } catch {
          // Non-blocking for assessment dossier
        }
      } catch (err: unknown) {
        if (!cancelled) {
          const msg = err instanceof ApiError ? err.userMessage : 'Failed to retrieve assessment dossier.';
          setError(msg);
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (isLoading) {
    return (
      <div className="py-24 text-center space-y-4 max-w-md mx-auto">
        <div className="size-10 rounded-full border-2 border-primary border-t-transparent animate-spin mx-auto" />
        <h2 className="text-base font-semibold text-foreground">Loading Assessment Dossier...</h2>
        <p className="text-xs text-foreground-muted">Retrieving verified volatility score, SHAP drivers, and policy checks.</p>
      </div>
    );
  }

  if (error || !assessment) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4">
        <Card className="p-8 border-border bg-surface space-y-4 text-center">
          <FileQuestion className="size-10 text-foreground-muted mx-auto" />
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-foreground">
              {error === 'Assessment record not found' ? 'Assessment Dossier Not Found' : 'Unable to Load Assessment'}
            </h2>
            <p className="text-xs text-foreground-secondary">
              {error === 'Assessment record not found'
                ? `No assessment evaluation exists for identifier '${id}'. Please verify the application ID or trigger a new assessment.`
                : error}
            </p>
          </div>
          <div className="flex items-center justify-center gap-3 pt-2">
            <Link href="/user/applications">
              <Button variant="outline" size="sm" className="rounded-full text-xs">
                <ArrowLeft className="size-3.5 mr-1" /> My Applications
              </Button>
            </Link>
            {error !== 'Assessment record not found' && (
              <Button
                variant="default"
                size="sm"
                onClick={() => fetchAssessment()}
                className="rounded-full text-xs"
              >
                <RefreshCw className="size-3.5 mr-1" /> Retry
              </Button>
            )}
          </div>
        </Card>
      </div>
    );
  }

  return (
    <PageTransition className="space-y-6 sm:space-y-8 w-full pb-16">
      {/* 1. TOP UTILITY BAR & BREADCRUMB */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
        <div className="flex items-center gap-3">
          <Link href="/user/dashboard">
            <Button variant="outline" size="sm" className="rounded-full gap-1.5 text-xs sm:text-sm px-4 cursor-pointer">
              <ArrowLeft className="size-3.5" /> Back to Dashboard
            </Button>
          </Link>
          <h1 className="text-sm sm:text-base font-semibold text-foreground">
            Credit Assessment Dossier{' '}
            <span className="text-xs sm:text-sm text-foreground-secondary font-mono font-normal">
              ({id.substring(0, 8)}...)
            </span>
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => window.print()}
            className="rounded-full gap-1.5 text-xs sm:text-sm text-foreground-secondary hover:text-foreground px-3.5 cursor-pointer"
          >
            <Printer className="size-3.5" /> Print Dossier
          </Button>
          <Button
            variant="pillOutline"
            size="sm"
            className="rounded-full gap-1.5 text-xs sm:text-sm px-3.5 cursor-pointer"
          >
            <Share2 className="size-3.5" /> Share Report
          </Button>
        </div>
      </div>

      {/* 2. HERO ASSESSMENT SCORE DISPLAY */}
      <section className="space-y-2">
        <CreditScoreCard assessment={assessment} />
      </section>

      {/* 2.5 INSUFFICIENT EVIDENCE ALERT (MISSING SIGNALS) */}
      {(assessment.isInsufficientEvidence || (assessment.missingSignals && assessment.missingSignals.length > 0)) && (
        <section>
          <Card className="p-6 bg-surface border-amber-500/30 dark:border-amber-500/20 space-y-3.5">
            <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400 font-semibold text-sm sm:text-base">
              <AlertTriangle className="size-4 shrink-0" />
              <span>Evidence Threshold Not Met — Required Signals Missing</span>
            </div>
            <p className="text-sm text-foreground-secondary leading-relaxed">
              The volatility-aware credit risk model could not synthesize an alternative score because core telemetry signals are missing or below minimal observation requirements:
            </p>
            <ul className="space-y-2 text-sm text-foreground">
              {(assessment.missingSignals && assessment.missingSignals.length > 0
                ? assessment.missingSignals
                : ['Continuous 30-day cashflow transaction history', 'Verified gig platform payout linkages']
              ).map((sig, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="size-1.5 rounded-full bg-amber-500 mt-2 shrink-0" />
                  <span className="font-mono text-xs sm:text-sm">{sig}</span>
                </li>
              ))}
            </ul>
            <div className="pt-2 flex items-center gap-3">
              <Link href="/user/profile">
                <Button variant="outline" size="sm" className="rounded-full text-xs sm:text-sm">
                  Manage Connected Accounts
                </Button>
              </Link>
              <Link href="/user/applications/new">
                <Button variant="default" size="sm" className="rounded-full text-xs sm:text-sm">
                  Submit Updated Application
                </Button>
              </Link>
            </div>
          </Card>
        </section>
      )}

      {/* 3. CONTEXTUAL AI RISK EXPLANATION */}
      <section>
        <AIInsightCard
          insight={
            assessment.isInsufficientEvidence
              ? 'Evaluation Refusal: Telemetry duration is below the minimum threshold required for automated risk scoring.'
              : 'Your alternative telemetry confirms steady weekly earning patterns with resilient rebound dynamics, indicating low credit risk.'
          }
          detail={
            assessment.isInsufficientEvidence
              ? 'Under RBI regulatory fair practice standards and CREDORA model governance, credit scores are never fabricated or estimated when core cashflow telemetry is missing. Please connect verified accounts to enable scoring.'
              : 'Traditional bureaus penalize gig income volatility as high risk. CREDORA evaluates verified 10-day recovery velocity and timely utility settlements to qualify you for fair credit evaluation.'
          }
          actionLabel="View Methodology"
        />
      </section>

      {/* 4. WHY THIS ASSESSMENT? (POSITIVE VS ATTENTION FACTORS) */}
      <section className="space-y-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs sm:text-sm font-semibold text-foreground-secondary uppercase tracking-wider">
            <Sparkles className="size-3.5 opacity-70" />
            <span>Explainable Evaluation Drivers</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            Why this assessment?
          </h2>
          <p className="text-sm text-foreground-secondary">
            Clear, non-technical translation of the alternative indicators that contributed to your score.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Positive Factors */}
          <Card className="space-y-4 p-6 bg-surface border border-border">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="size-4.5 text-foreground" />
                <h3 className="text-sm sm:text-base font-semibold text-foreground uppercase tracking-wider">
                  Key Positive Factors (Strengths)
                </h3>
              </div>
              <Badge variant="riskLower" className="text-xs">High Impact</Badge>
            </div>

            <ul className="space-y-3.5 text-sm text-foreground-secondary">
              {assessment.keyPositiveFactors.length > 0 ? (
                assessment.keyPositiveFactors.map((f) => (
                  <li key={f.id} className="space-y-1">
                    <div className="font-semibold text-foreground flex items-center gap-1.5">
                      <span className="size-1.5 rounded-full bg-foreground" />
                      <span>{f.title}</span>
                    </div>
                    <p className="text-foreground-secondary leading-relaxed pl-3 text-xs sm:text-sm">
                      {f.description}
                    </p>
                  </li>
                ))
              ) : (
                <li className="text-foreground-secondary italic text-sm">No positive factors flagged.</li>
              )}
            </ul>
          </Card>

          {/* Attention Factors */}
          <Card className="space-y-4 p-6 bg-surface border border-border">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertTriangle className="size-4.5 text-foreground" />
                <h3 className="text-sm sm:text-base font-semibold text-foreground uppercase tracking-wider">
                  Attention Areas (To Improve)
                </h3>
              </div>
              <Badge variant="outline" className="text-xs">Monitored</Badge>
            </div>

            <ul className="space-y-3.5 text-sm text-foreground-secondary">
              {assessment.keyAttentionFactors.length > 0 ? (
                assessment.keyAttentionFactors.map((f) => (
                  <li key={f.id} className="space-y-1">
                    <div className="font-semibold text-foreground flex items-center gap-1.5">
                      <span className="size-1.5 rounded-full bg-foreground-secondary" />
                      <span>{f.title}</span>
                    </div>
                    <p className="text-foreground-secondary leading-relaxed pl-3 text-xs sm:text-sm">
                      {f.description}
                    </p>
                  </li>
                ))
              ) : (
                <li className="text-foreground-secondary italic text-sm">No critical attention factors identified.</li>
              )}
            </ul>
          </Card>
        </div>
      </section>

      {/* 5. EXPLAINABLE SHAP CONTRIBUTIONS */}
      <section className="space-y-3">
        <div className="space-y-1">
          <h2 className="text-lg sm:text-xl font-bold text-foreground">
            Feature Contribution Analysis
          </h2>
          <p className="text-sm text-foreground-secondary">
            Mathematical impact of each telemetry feature on your synthesized score.
          </p>
        </div>

        <FeatureContributionCard contributions={assessment.featureContributions} />
      </section>

      {/* 6. CASHFLOW VOLATILITY TRACKING CHART */}
      {!assessment.isInsufficientEvidence && assessment.volatilityProfile && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs sm:text-sm font-semibold uppercase tracking-wider text-foreground-secondary">
              Weekly Inflow Rhythm & Rebound Curve
            </h2>
            <span className="text-xs sm:text-sm text-foreground-secondary font-medium">Verified Telemetry</span>
          </div>

          <CashflowVolatilityChart
            data={cashflowSeries || undefined}
            recoveryRate={
              assessment.volatilityProfile.recoveryRateAfterLowIncome != null
                ? Math.round(assessment.volatilityProfile.recoveryRateAfterLowIncome * 100)
                : null
            }
            title="Verified Inflow Rhythm & Rebound Curve"
          />
        </section>
      )}
      {assessment.isInsufficientEvidence && (
        <section className="p-6 rounded-2xl bg-surface border border-border text-center space-y-2">
          <TrendingUp className="size-6 text-foreground-secondary mx-auto" />
          <h3 className="text-sm font-semibold text-foreground">Cashflow Rhythm Curve Unavailable</h3>
          <p className="text-xs sm:text-sm text-foreground-secondary max-w-md mx-auto">
            Continuous cashflow and recovery trajectory tracking requires at least 30 days of observed platform inflow telemetry.
          </p>
        </section>
      )}

      {/* 7. STATUTORY DPDP & MODEL DISCLAIMER */}
      {assessment.disclaimer && (
        <section className="pt-4 border-t border-border">
          <div className="flex items-start gap-2.5 p-4 rounded-xl bg-surface border border-border text-xs sm:text-sm text-foreground-secondary">
            <Info className="size-4 shrink-0 mt-0.5 text-foreground-secondary" />
            <div className="space-y-0.5">
              <span className="font-semibold text-foreground block">Model Governance & Statutory Disclaimer</span>
              <p className="leading-relaxed">{assessment.disclaimer}</p>
            </div>
          </div>
        </section>
      )}
    </PageTransition>
  );
}
