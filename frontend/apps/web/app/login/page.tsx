'use client';

import React, { useState, useEffect, Suspense } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  Sparkles,
  ShieldCheck,
  User,
  Lock,
  Mail,
  Sun,
  Moon,
  KeyRound,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { useTheme } from '@/components/theme/ThemeProvider';
import { cn } from '@/lib/utils';
import {
  useAuth,
  UserRole,
} from '@/components/auth/AuthContext';
import {
  AuthFormCard,
  AuthSubmitButton,
  AuthAlert,
  getAuthInputClassName,
  AuthStatus,
} from '@/components/auth/AuthFeedback';

const DEMO_PRESETS = {
  applicant: {
    name: 'Arjun Verma',
    email: 'arjun.verma@example.com',
    password: 'Password123!',
    portalRole: 'applicant' as UserRole,
  },
  student: {
    name: 'Ananya Patel',
    email: 'student.demo@credora.example',
    password: 'Password123!',
    portalRole: 'applicant' as UserRole,
  },
  reviewer: {
    name: 'Priya Sharma',
    email: 'reviewer@parakh.internal',
    password: 'Password123!',
    portalRole: 'reviewer' as UserRole,
  },
};


function LoginFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialRole = (searchParams.get('role') as UserRole) || 'applicant';
  const redirectUrl = searchParams.get('redirect');

  const [activeRole, setActiveRole] = useState<UserRole>(
    initialRole === 'admin'
      ? 'admin'
      : initialRole === 'reviewer'
        ? 'reviewer'
        : 'applicant'
  );
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [authStatus, setAuthStatus] = useState<AuthStatus>('idle');
  const [shakeKey, setShakeKey] = useState(0);

  const { isDark, toggleTheme } = useTheme();
  const { login, isAuthenticated, role: userRole } = useAuth();

  // If already authenticated in current role, redirect immediately
  useEffect(() => {
    if (isAuthenticated) {
      const roleUpper = userRole?.toUpperCase();
      if (roleUpper === 'REVIEWER' || roleUpper === 'ADMIN') {
        router.push(redirectUrl || '/admin/dashboard');
      } else if (roleUpper === 'APPLICANT') {
        router.push(redirectUrl || '/user/dashboard');
      }
    }
  }, [isAuthenticated, userRole, redirectUrl, router]);

  // Role selection initialized from URL param; user actions update activeRole directly

  // Reset error state when typing and auto-detect role for seamless demo experience
  const handleInputChange = (setter: (val: string) => void) => (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    const val = e.target.value;
    setter(val);
    if (authStatus === 'error') {
      setAuthStatus('idle');
      setError(null);
    }
    const clean = val.trim().toLowerCase();
    if (activeRole !== 'admin' && (clean === DEMO_PRESETS.reviewer.email.toLowerCase() || clean.endsWith('.internal'))) {
      setActiveRole('reviewer');
    } else if (activeRole !== 'admin' && clean === DEMO_PRESETS.applicant.email.toLowerCase()) {
      setActiveRole('applicant');
    }
  };

  const getDestinationUrl = (role?: string, userEmail?: string) => {
    const roleUpper = role?.toUpperCase();
    if (roleUpper === 'REVIEWER' || roleUpper === 'ADMIN') {
      return redirectUrl && redirectUrl.startsWith('/admin') ? redirectUrl : '/admin/dashboard';
    }
    const cleanEmail = (userEmail || email).trim().toLowerCase();
    if (cleanEmail === DEMO_PRESETS.student.email.toLowerCase() || cleanEmail.includes('student')) {
      return redirectUrl && redirectUrl.startsWith('/user') ? redirectUrl : '/user/student';
    }
    return redirectUrl && redirectUrl.startsWith('/user') ? redirectUrl : '/user/dashboard';
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!email.trim() && !password.trim()) {
      setError('Please enter your email and account password.');
      setAuthStatus('error');
      setShakeKey((k) => k + 1);
      return;
    }
    if (!email.trim()) {
      setError('Please enter your email address.');
      setAuthStatus('error');
      setShakeKey((k) => k + 1);
      return;
    }
    if (!password.trim()) {
      setError('Please enter your account password.');
      setAuthStatus('error');
      setShakeKey((k) => k + 1);
      return;
    }

    setAuthStatus('submitting');
    setIsSubmitting(true);

    try {
      const cleanEmail = email.trim().toLowerCase();
      const targetRole =
        activeRole === 'admin'
          ? 'admin'
          : cleanEmail === DEMO_PRESETS.reviewer.email.toLowerCase() || cleanEmail.endsWith('.internal')
            ? 'reviewer'
            : activeRole;

      const authUser = await login({
        email,
        password,
        portalRole: targetRole,
      });

      // Verification passed!
      setAuthStatus('success');
      setError(null);

      // Brief confirmation window to showcase verification
      setTimeout(() => {
        router.push(getDestinationUrl(authUser.role, authUser.email));
      }, 400);
    } catch (err: unknown) {
      const msg =
        err instanceof Error
          ? err.message
          : 'Invalid email or password. Please check your credentials and try again.';
      setError(msg);
      setAuthStatus('error');
      setShakeKey((k) => k + 1);
      setIsSubmitting(false);
    }
  };

  const handleFillDemo = (presetKey: 'applicant' | 'student' | 'reviewer') => {
    setError(null);
    setAuthStatus('idle');
    const preset = DEMO_PRESETS[presetKey];
    setEmail(preset.email);
    setPassword(preset.password);
    setActiveRole(preset.portalRole);
  };

  const handleDemoLogin = async (presetKey: 'applicant' | 'student' | 'reviewer') => {
    setError(null);
    const preset = DEMO_PRESETS[presetKey];

    // Populate UI fields
    setEmail(preset.email);
    setPassword(preset.password);
    setActiveRole(preset.portalRole);

    setAuthStatus('submitting');
    setIsSubmitting(true);

    try {
      const authUser = await login({
        email: preset.email,
        password: preset.password,
        portalRole: preset.portalRole,
      });

      setAuthStatus('success');
      setError(null);

      setTimeout(() => {
        router.push(getDestinationUrl(authUser.role, preset.email));
      }, 400);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Demo authentication failed.';
      setError(msg);
      setAuthStatus('error');
      setShakeKey((k) => k + 1);
      setIsSubmitting(false);
    }
  };


  return (
    <div className="relative min-h-screen w-full flex flex-col justify-between bg-background text-foreground transition-colors duration-200 overflow-x-hidden">
      {/* Subtle Background Silk Line Motifs */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden opacity-35 dark:opacity-20">
        <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-gradient-to-br from-blue-400/20 to-indigo-500/10 blur-3xl" />
        <div className="absolute top-1/2 -right-32 w-96 h-96 rounded-full bg-gradient-to-bl from-purple-400/15 to-transparent blur-3xl" />
        <svg
          className="absolute inset-0 w-full h-full stroke-foreground/[0.04] dark:stroke-white/[0.04]"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path d="M-100,100 C300,50 600,250 1200,150 S1800,400 2400,200" fill="none" strokeWidth="1" />
          <path d="M-100,250 C400,180 700,400 1300,280 S1700,500 2400,380" fill="none" strokeWidth="1" />
        </svg>
      </div>

      {/* Top Header Bar */}
      <header className="relative z-10 w-full border-b border-border bg-surface/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#472393] text-white dark:bg-foreground dark:text-background font-black shadow-xs transition-transform group-hover:scale-105">
              <Sparkles className="size-4" />
            </div>
            <div className="flex flex-col">
              <span className="text-base sm:text-lg font-black tracking-tight text-foreground flex items-center gap-1.5">
                CREDORA
                <span className="text-xs font-mono uppercase tracking-wider text-foreground-secondary px-1.5 py-0.5 rounded-full bg-surface-elevated border border-border">
                  Access Control
                </span>
              </span>
            </div>
          </Link>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle Theme"
              className="flex items-center justify-center size-8 rounded-full bg-surface-elevated border border-border text-foreground-secondary hover:text-foreground hover:bg-surface-highlight transition-colors cursor-pointer"
            >
              {isDark ? <Sun className="size-3.5" /> : <Moon className="size-3.5" />}
            </button>
            <Link href="/">
              <Button variant="ghost" size="sm" className="text-xs sm:text-sm text-foreground-secondary hover:text-foreground">
                Back to Home
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Authentication Container */}
      <main className="relative z-10 flex-1 flex items-center justify-center px-4 py-10 sm:px-6 lg:px-8">
        <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start">
          {/* Left Column: Role Switcher + Sign-In Form */}
          <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none space-y-5">
          {/* Role Switcher Pills */}
          <div className="flex p-1 rounded-2xl bg-surface-elevated border border-border shadow-xs">
            <button
              type="button"
              data-testid="portal-tab-applicant"
              onClick={() => {
                setActiveRole('applicant');
                setError(null);
              }}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer ${
                activeRole === 'applicant'
                  ? 'bg-[#472393] text-white shadow-xs dark:bg-surface dark:text-foreground dark:border dark:border-border'
                  : 'text-foreground-secondary hover:text-[#472393] hover:bg-[#F5F1FF] dark:hover:text-foreground dark:hover:bg-transparent'
              }`}
            >
              <User className="size-4" />
              <span>Applicant</span>
            </button>
            <button
              type="button"
              data-testid="portal-tab-reviewer"
              onClick={() => {
                setActiveRole('reviewer');
                setError(null);
              }}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer ${
                activeRole === 'reviewer'
                  ? 'bg-[#472393] text-white shadow-xs dark:bg-surface dark:text-foreground dark:border dark:border-border'
                  : 'text-foreground-secondary hover:text-[#472393] hover:bg-[#F5F1FF] dark:hover:text-foreground dark:hover:bg-transparent'
              }`}
            >
              <ShieldCheck className="size-4" />
              <span>Reviewer</span>
            </button>
            <button
              type="button"
              data-testid="portal-tab-admin"
              onClick={() => {
                setActiveRole('admin');
                setError(null);
              }}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 px-2 rounded-xl text-xs sm:text-sm font-semibold transition-all cursor-pointer ${
                activeRole === 'admin'
                  ? 'bg-[#472393] text-white shadow-xs dark:bg-surface dark:text-foreground dark:border dark:border-border'
                  : 'text-foreground-secondary hover:text-[#472393] hover:bg-[#F5F1FF] dark:hover:text-foreground dark:hover:bg-transparent'
              }`}
            >
              <KeyRound className="size-4" />
              <span>Admin</span>
            </button>
          </div>

          {/* Form Card */}
          <AuthFormCard status={authStatus} shakeKey={shakeKey}>
            {/* Header copy */}
            <div className="space-y-1 mb-6">
              <div className="flex items-center justify-between">
                <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-foreground">
                  {activeRole === 'applicant'
                    ? 'Applicant Sign In'
                    : activeRole === 'admin'
                      ? 'Administration Sign In'
                      : 'Credit Reviewer Authentication'}
                </h1>
                <Badge variant={activeRole === 'applicant' ? 'secondary' : 'default'} className="text-xs">
                  {activeRole === 'applicant'
                    ? 'Public Access'
                    : activeRole === 'admin'
                      ? 'Restricted'
                      : 'Institutional'}
                </Badge>
              </div>
              <p className="text-xs sm:text-sm text-foreground-secondary leading-relaxed">
                {activeRole === 'applicant'
                  ? 'Access your alternative credit assessments, verification status, and profile.'
                  : activeRole === 'admin'
                    ? 'Authorized system administration. Access controls, analytics, and audit logs are strictly enforced.'
                    : 'Certified fiduciary workstation. Session actions are logged and cryptographically audited.'}
              </p>
            </div>

            {/* Error / Success Feedback Alert */}
            <AuthAlert
              status={authStatus}
              error={error}
              successMessage="Credentials verified. Redirecting to workspace..."
            />

            {/* Form */}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label
                  htmlFor="login-email"
                  className="text-xs sm:text-sm font-medium text-foreground-secondary"
                >
                  {activeRole === 'applicant' ? 'Mobile Number or Email' : 'Enterprise Work Email'}
                </label>
                <div className="relative">
                  <Mail className="size-4 text-foreground-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <Input
                    id="login-email"
                    name="email"
                    type={activeRole === 'applicant' ? 'text' : 'email'}
                    inputMode="email"
                    autoComplete="username"
                    data-testid="login-email-input"
                    placeholder={
                      activeRole === 'applicant' ? 'e.g. arjun.verma@example.com' : 'name@parakh.internal'
                    }
                    value={email}
                    onChange={handleInputChange(setEmail)}
                    className={cn(
                      'pl-9 text-sm h-10 bg-background text-foreground placeholder:text-foreground-muted',
                      getAuthInputClassName(authStatus)
                    )}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="login-password"
                    className="text-xs sm:text-sm font-medium text-foreground-secondary"
                  >
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={() => setError('Password reset instructions will be sent to verified contact.')}
                    className="text-xs sm:text-sm text-foreground-secondary hover:text-foreground transition-colors cursor-pointer"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <Lock className="size-4 text-foreground-secondary absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <Input
                    id="login-password"
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    data-testid="login-password-input"
                    placeholder="••••••••••••"
                    value={password}
                    onChange={handleInputChange(setPassword)}
                    className={cn(
                      'pl-9 text-sm h-10 bg-background text-foreground placeholder:text-foreground-muted',
                      getAuthInputClassName(authStatus)
                    )}
                  />
                </div>
              </div>

              {/* MFA Field for Reviewer */}
              {activeRole === 'reviewer' && (
                <div className="space-y-1.5 pt-1">
                  <div className="flex items-center justify-between">
                    <label className="text-xs sm:text-sm font-medium text-foreground-secondary flex items-center gap-1">
                      <KeyRound className="size-3.5 text-foreground-secondary" /> Security Token / MFA Code
                    </label>
                    <span className="text-xs text-foreground-secondary">Station 04 Required</span>
                  </div>
                  <Input
                    type="text"
                    placeholder="6-digit authenticator code (optional in demo)"
                    value={mfaCode}
                    onChange={handleInputChange(setMfaCode)}
                    maxLength={6}
                    className={cn(
                      'text-sm h-10 font-mono tracking-widest bg-background text-foreground placeholder:text-foreground-muted',
                      getAuthInputClassName(authStatus)
                    )}
                  />
                </div>
              )}

              {/* Remember checkbox */}
              <div className="flex items-center justify-between pt-1">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="rounded border-border text-primary focus:ring-primary size-4 accent-primary"
                  />
                  <span className="text-xs sm:text-sm text-foreground-secondary">Remember session</span>
                </label>
              </div>

              {/* Submit Button with Animated Verification State */}
              <AuthSubmitButton
                status={authStatus}
                disabled={isSubmitting}
                idleText={
                  activeRole === 'applicant'
                    ? 'Sign In to Applicant Portal'
                    : 'Authenticate as Credit Reviewer'
                }
                submittingText={
                  activeRole === 'applicant'
                    ? 'Verifying Applicant Credentials...'
                    : 'Verifying Reviewer Credentials...'
                }
                successText="Credentials Verified"
              />
            </form>

            {/* Bottom Links */}
            <div className="mt-6 pt-4 border-t border-border text-center">
              {activeRole === 'applicant' ? (
                <p className="text-xs sm:text-sm text-foreground-secondary">
                  Don&apos;t have an Applicant account?{' '}
                  <Link
                    href="/signup?role=applicant"
                    className="font-semibold text-[#472393] hover:text-[#3B1B7A] dark:text-foreground hover:underline underline-offset-4"
                  >
                    Create Applicant Account
                  </Link>
                </p>
              ) : (
                <p className="text-xs sm:text-sm text-foreground-secondary leading-relaxed">
                  Notice: Credit Reviewer credentials are strictly issued and managed by enterprise risk administration.
                  Public registration is disabled by policy.
                </p>
              )}
            </div>
          </AuthFormCard>
          </div>

          {/* Right Column: Demo Mode • Pre-provisioned Credentials */}
          <div className="lg:col-span-6 w-full rounded-2xl border border-border bg-surface-elevated p-5 sm:p-6 shadow-xs space-y-4 transition-colors duration-200">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#472393] text-white dark:bg-foreground dark:text-background">
                  <KeyRound className="size-3.5" />
                </div>
                <h2 className="text-xs sm:text-sm font-bold uppercase tracking-wider text-foreground">
                  Demo Mode • Pre-provisioned Credentials
                </h2>
              </div>
              <Badge variant="outline" className="text-xs font-mono shrink-0">
                Validated Auth
              </Badge>
            </div>
            <p className="text-xs sm:text-sm text-foreground-secondary leading-relaxed">
              Test authentication using the registered demo credentials below. Every action passes through full credential and role verification.
            </p>

            <div className="flex flex-col gap-3 pt-1">
              {/* Gig Worker Demo Card */}
              <div className="flex flex-col gap-3 p-4 rounded-xl border border-border bg-surface text-left">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-foreground">
                        Gig Worker Demo
                      </span>
                      <Badge variant="outline" className="text-xs py-0 px-2 shrink-0">
                        Gig Worker
                      </Badge>
                    </div>
                    <p className="text-xs sm:text-sm text-foreground-secondary mt-0.5 font-medium">
                      {DEMO_PRESETS.applicant.name}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleFillDemo('applicant')}
                      className="text-xs h-8 px-3 font-medium whitespace-nowrap"
                    >
                      Fill Form
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => handleDemoLogin('applicant')}
                      disabled={isSubmitting}
                      className="text-xs h-8 px-3 font-semibold whitespace-nowrap"
                    >
                      Sign In
                    </Button>
                  </div>
                </div>
                <div className="text-xs font-mono text-foreground-secondary bg-surface-highlight/50 px-3 py-2 rounded-lg border border-border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                  <span><span className="font-semibold text-foreground">Email:</span> {DEMO_PRESETS.applicant.email}</span>
                  <span><span className="font-semibold text-foreground">Pass:</span> {DEMO_PRESETS.applicant.password}</span>
                </div>
              </div>

              {/* Student Demo Card */}
              <div className="flex flex-col gap-3 p-4 rounded-xl border border-border bg-surface text-left">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-foreground">
                        Student Demo
                      </span>
                      <Badge variant="outline" className="text-xs py-0 px-2 shrink-0">
                        Student
                      </Badge>
                    </div>
                    <p className="text-xs sm:text-sm text-foreground-secondary mt-0.5 font-medium">
                      {DEMO_PRESETS.student.name}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleFillDemo('student')}
                      className="text-xs h-8 px-3 font-medium whitespace-nowrap"
                    >
                      Fill Form
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => handleDemoLogin('student')}
                      disabled={isSubmitting}
                      className="text-xs h-8 px-3 font-semibold whitespace-nowrap"
                    >
                      Sign In
                    </Button>
                  </div>
                </div>
                <div className="text-xs font-mono text-foreground-secondary bg-surface-highlight/50 px-3 py-2 rounded-lg border border-border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                  <span><span className="font-semibold text-foreground">Email:</span> {DEMO_PRESETS.student.email}</span>
                  <span><span className="font-semibold text-foreground">Pass:</span> {DEMO_PRESETS.student.password}</span>
                </div>
              </div>

              {/* Reviewer Demo Card */}
              <div className="flex flex-col gap-3 p-4 rounded-xl border border-border bg-surface text-left">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-foreground">
                        Credit Reviewer Demo
                      </span>
                      <Badge variant="outline" className="text-xs py-0 px-2 shrink-0">
                        Reviewer
                      </Badge>
                    </div>
                    <p className="text-xs sm:text-sm text-foreground-secondary mt-0.5 font-medium">
                      {DEMO_PRESETS.reviewer.name}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleFillDemo('reviewer')}
                      className="text-xs h-8 px-3 font-medium whitespace-nowrap"
                    >
                      Fill Form
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => handleDemoLogin('reviewer')}
                      disabled={isSubmitting}
                      className="text-xs h-8 px-3 font-semibold whitespace-nowrap"
                    >
                      Authenticate
                    </Button>
                  </div>
                </div>
                <div className="text-xs font-mono text-foreground-secondary bg-surface-highlight/50 px-3 py-2 rounded-lg border border-border flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                  <span><span className="font-semibold text-foreground">Email:</span> {DEMO_PRESETS.reviewer.email}</span>
                  <span><span className="font-semibold text-foreground">Pass:</span> {DEMO_PRESETS.reviewer.password}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* Institutional Footer */}
      <footer className="relative z-10 w-full border-t border-border py-4 text-center">
        <p className="text-xs sm:text-sm text-foreground-secondary">
          © 2026 CREDORA Protocol • Volatility-Aware Credit Intelligence • Human Fiduciary Governance
        </p>
      </footer>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen w-full flex items-center justify-center bg-background text-foreground">
          <div className="flex items-center gap-2 text-xs font-mono text-foreground-muted">
            <Sparkles className="size-4 animate-spin text-foreground" />
            Loading authentication station...
          </div>
        </div>
      }
    >
      <LoginFormContent />
    </Suspense>
  );
}
