'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Home, FileText, Plus, BarChart3, User, GraduationCap, LucideIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAuth } from '@/components/auth/AuthContext';
import { api } from '@parakh/api';

interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  isAction?: boolean;
}

export function MobileNav() {
  const pathname = usePathname();
  const { user, role } = useAuth();
  const userRole = (user?.role || role)?.toUpperCase();
  const isReviewer = userRole === 'REVIEWER' || userRole === 'ADMIN';
  const [applicantSegment, setApplicantSegment] = useState<'STUDENT' | 'GIG_WORKER' | null>(null);

  useEffect(() => {
    let isMounted = true;
    if (isReviewer || !user?.id) {
      setApplicantSegment(null);
      return;
    }
    api
      .getApplicantByUserId(user.id)
      .then((profile) => {
        if (!isMounted || !profile) return;
        if (profile.applicant_segment === 'STUDENT' || profile.applicant_segment === 'GIG_WORKER') {
          setApplicantSegment(profile.applicant_segment);
        } else {
          setApplicantSegment('GIG_WORKER');
        }
      })
      .catch(() => {
        if (isMounted) setApplicantSegment('GIG_WORKER');
      });
    return () => {
      isMounted = false;
    };
  }, [isReviewer, user?.id]);

  if (pathname === '/' || pathname === '/login' || pathname === '/signup' || pathname === '/unauthorized') {
    return null;
  }

  const isStudent = !isReviewer && applicantSegment === 'STUDENT';

  const studentNavItems: NavItem[] = [
    { href: '/user/student', label: 'Student', icon: GraduationCap },
    { href: '/user/applications', label: 'Apps', icon: FileText },
    { href: '/user/results', label: 'Report', icon: BarChart3 },
    { href: '/user/profile', label: 'Profile', icon: User },
  ];

  const userNavItems: NavItem[] = [
    { href: '/user/dashboard', label: 'Home', icon: Home },
    { href: '/user/applications', label: 'Applications', icon: FileText },
    { href: '/user/applications/new', label: 'Assess', icon: Plus, isAction: true },
    { href: '/user/results', label: 'Report', icon: BarChart3 },
    { href: '/user/profile', label: 'Profile', icon: User },
  ];

  const adminNavItems: NavItem[] = [
    { href: '/admin/dashboard', label: 'Overview', icon: Home },
    { href: '/admin/applications', label: 'Queue', icon: FileText },
    { href: '/admin/students', label: 'Students', icon: GraduationCap },
    { href: '/admin/analytics', label: 'Analytics', icon: BarChart3 },
    { href: '/admin/profile', label: 'Profile', icon: User },
  ];

  const navItems = isReviewer ? adminNavItems : isStudent ? studentNavItems : userNavItems;

  return (
    <div className="fixed bottom-4 inset-x-0 z-50 flex justify-center px-4 md:hidden pointer-events-none">
      <nav className="pointer-events-auto flex items-center justify-around gap-1 bg-surface/95 dark:bg-[#121416]/95 backdrop-blur-xl border border-border rounded-full px-3 py-2 shadow-2xl w-full max-w-sm transition-colors duration-200">
        {navItems.map((item) => {
          const isActive =
            pathname === item.href ||
            (item.href === '/user/results' && pathname.startsWith('/user/results'));
          const Icon = item.icon;

          if (item.isAction) {
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-label={item.label}
                className="flex items-center justify-center -my-3 group"
              >
                <div className="size-11 rounded-full bg-primary text-primary-foreground flex items-center justify-center shadow-md active:scale-95 transition-transform group-hover:scale-105">
                  <Icon className="size-5 font-bold" />
                </div>
              </Link>
            );
          }

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                'flex flex-col items-center justify-center py-1 px-3 rounded-full text-xs font-semibold transition-colors',
                isActive
                  ? 'text-[#472393] font-bold dark:text-foreground'
                  : 'text-foreground-secondary hover:text-[#472393] dark:hover:text-foreground'
              )}
            >
              <Icon className="size-4.5 mb-0.5" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
