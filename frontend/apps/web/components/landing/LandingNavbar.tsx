'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, Sun, Moon, Menu, X, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useTheme } from '@/components/theme/ThemeProvider';

export function LandingNavbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const { isDark, toggleTheme } = useTheme();
  const shouldReduceMotion = useReducedMotion();

  const navLinks = [
    { label: 'Home', href: '/', active: true },
    { label: 'How It Works', href: '#how-it-works' },
    { label: 'Features', href: '#features' },
    { label: 'For Institutions', href: '#institutions' },
    { label: 'About', href: '#about' },
  ];

  return (
    <header className="relative z-30 w-full pt-4 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
      <div className="flex items-center justify-between h-14 px-4 sm:px-5 rounded-xl bg-white/95 dark:bg-[#0D0E10]/90 backdrop-blur-md border border-border shadow-xs transition-colors duration-200 gap-4">
        {/* Brand / Logo */}
        <Link href="/" className="flex items-center gap-2.5 group shrink-0 whitespace-nowrap">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground font-semibold text-sm tracking-tight">
            C
          </div>
          <span className="text-base sm:text-lg font-semibold tracking-tight text-foreground">
            CREDORA
          </span>
        </Link>

        {/* Desktop Center Navigation Links */}
        <nav
          className="hidden lg:flex items-center gap-1"
          onMouseLeave={() => setHoveredIdx(null)}
        >
          {navLinks.map((link, idx) => {
            const isHovered = hoveredIdx === idx;
            return (
              <Link
                key={link.label}
                href={link.href}
                onMouseEnter={() => setHoveredIdx(idx)}
                onFocus={() => setHoveredIdx(idx)}
                onBlur={() => setHoveredIdx(null)}
                className={`relative px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 ${
                  link.active
                    ? 'text-primary dark:text-foreground font-semibold'
                    : isHovered
                    ? 'text-foreground'
                    : 'text-foreground-secondary'
                }`}
              >
                {link.active && (
                  <span
                    className="absolute inset-0 rounded-lg bg-primary/10 dark:bg-white/[0.08] -z-10"
                    aria-hidden="true"
                  />
                )}

                {!link.active && isHovered && (
                  <motion.span
                    layoutId={shouldReduceMotion ? undefined : 'navbar-hover-pill'}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={
                      shouldReduceMotion
                        ? { duration: 0.05 }
                        : { duration: 0.14, ease: 'easeOut' }
                    }
                    className="absolute inset-0 rounded-lg bg-surface-elevated -z-10"
                    aria-hidden="true"
                  />
                )}

                <span className="relative z-10">{link.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Right Actions & Portal Links */}
        <div className="hidden md:flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle Theme"
            className="flex items-center justify-center size-8 rounded-lg bg-surface-elevated border border-border text-foreground-secondary hover:text-foreground transition-colors cursor-pointer"
          >
            {isDark ? <Sun className="size-3.5" /> : <Moon className="size-3.5" />}
          </button>

          <Link href="/login?role=applicant" className="whitespace-nowrap">
            <Button
              variant="default"
              size="sm"
              className="rounded-lg text-xs sm:text-sm font-semibold h-8.5 px-3.5 gap-1.5 whitespace-nowrap cursor-pointer"
            >
              <span>Applicant Portal</span>
              <ArrowRight className="size-3.5" />
            </Button>
          </Link>

          <Link href="/login?role=reviewer" className="whitespace-nowrap">
            <Button
              variant="outline"
              size="sm"
              className="rounded-lg text-xs sm:text-sm font-semibold h-8.5 px-3.5 gap-1.5 whitespace-nowrap cursor-pointer"
            >
              <ShieldCheck className="size-3.5" />
              <span>Credit Reviewer</span>
            </Button>
          </Link>
        </div>

        {/* Mobile/Tablet Hamburger Button */}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          aria-label="Open mobile menu"
          className="flex lg:hidden p-2 rounded-lg text-foreground-secondary hover:text-foreground hover:bg-surface-highlight cursor-pointer"
        >
          {mobileMenuOpen ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </div>

      {/* Mobile/Tablet Expanded Menu */}
      {mobileMenuOpen && (
        <div className="lg:hidden mt-2 p-4 rounded-xl bg-surface/95 dark:bg-[#0D0E10]/95 backdrop-blur-xl border border-border shadow-lg space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <span className="text-sm font-bold text-foreground">Menu</span>
            <button
              type="button"
              onClick={toggleTheme}
              className="flex items-center gap-1.5 text-xs sm:text-sm font-medium text-foreground-secondary px-2.5 py-1 rounded-full bg-surface-elevated border border-border cursor-pointer"
            >
              {isDark ? <Sun className="size-3" /> : <Moon className="size-3" />}
              <span>{isDark ? 'Light Mode' : 'Dark Mode'}</span>
            </button>
          </div>

          <nav className="flex flex-col gap-1">
            {navLinks.map((link) => (
              <Link
                key={link.label}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className={`px-3 py-2 rounded-xl text-sm font-medium transition-colors duration-150 ${
                  link.active
                    ? 'bg-[#F1ECFF] text-[#472393] border border-[rgba(71,35,147,0.18)] dark:border-transparent dark:bg-surface-elevated dark:text-foreground font-bold'
                    : 'text-[#472393] hover:text-[#472393] hover:bg-[#F5F1FF] dark:text-foreground-secondary dark:hover:text-foreground dark:hover:bg-surface-highlight'
                }`}
              >
                {link.label}
              </Link>
            ))}
          </nav>

          <div className="pt-2 border-t border-border flex flex-col gap-2">
            <Link href="/login?role=applicant" onClick={() => setMobileMenuOpen(false)}>
              <Button
                variant="default"
                size="sm"
                className="w-full justify-center rounded-xl text-sm gap-1.5 h-10 bg-[#472393] text-white hover:bg-[#5630A3] active:bg-[#3B1D7A] border-transparent dark:bg-secondary dark:text-secondary-foreground dark:border-border dark:hover:bg-surface-elevated"
              >
                <span>Applicant Portal</span>
                <ArrowRight className="size-3 text-white/90 dark:text-foreground-muted" />
              </Button>
            </Link>

            <Link href="/login?role=reviewer" onClick={() => setMobileMenuOpen(false)}>
              <Button
                variant="secondary"
                size="sm"
                className="w-full justify-center rounded-xl text-sm font-bold h-10 bg-white text-[#472393] border border-[rgba(71,35,147,0.22)] hover:bg-[#F6F2FF] hover:border-[rgba(71,35,147,0.35)] dark:bg-primary dark:text-primary-foreground dark:border-transparent dark:hover:bg-primary/90"
              >
                <ShieldCheck className="size-3.5 mr-1 text-[#472393] dark:text-primary-foreground" />
                <span>Credit Reviewer</span>
              </Button>
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
