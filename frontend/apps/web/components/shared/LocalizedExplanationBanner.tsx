'use client';

import React, { useEffect, useState } from 'react';
import { Globe, Info } from 'lucide-react';
import {
  api,
  ApiError,
  type BackendExplanationDomain,
  type BackendLocalizedExplanationResponse,
  type BackendSupportedLocale,
} from '@parakh/api';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';

interface LocalizedExplanationBannerProps {
  domain: BackendExplanationDomain;
  sourceId: string;
}

export function LocalizedExplanationBanner({ domain, sourceId }: LocalizedExplanationBannerProps) {
  const [locale, setLocale] = useState<BackendSupportedLocale>(() => {
    if (typeof window !== 'undefined') {
      const saved = window.localStorage.getItem('credora_locale');
      if (saved === 'hi' || saved === 'en') return saved;
    }
    return 'en';
  });
  const [explanation, setExplanation] = useState<BackendLocalizedExplanationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!sourceId) return;
    let cancelled = false;
    api
      .getLocalizedExplanation(domain, sourceId, locale)
      .then((res) => {
        if (!cancelled) {
          setExplanation(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Unable to load localized explanation.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [domain, sourceId, locale]);

  const handleSelectLocale = (next: BackendSupportedLocale) => {
    setLocale(next);
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('credora_locale', next);
    }
  };

  return (
    <Card className="p-4 space-y-3 border-primary/25">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
          <Globe className="size-4 text-primary" />
          <span>{locale === 'hi' ? 'सरल भाषा स्पष्टीकरण (हिन्दी / English)' : 'Plain-Language Explanation (English / हिन्दी)'}</span>
        </div>
        <div className="flex items-center gap-1.5 text-xs" role="group" aria-label="Explanation Language Selector">
          <button
            type="button"
            onClick={() => handleSelectLocale('en')}
            className={`px-2.5 py-1 rounded border ${
              locale === 'en' ? 'bg-primary text-primary-foreground border-primary' : 'bg-surface text-foreground border-border'
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => handleSelectLocale('hi')}
            className={`px-2.5 py-1 rounded border ${
              locale === 'hi' ? 'bg-primary text-primary-foreground border-primary' : 'bg-surface text-foreground border-border'
            }`}
          >
            हिन्दी (Hindi)
          </button>
        </div>
      </div>

      {error && <p className="text-xs text-destructive">{error}</p>}

      {explanation && (
        <div className="space-y-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-foreground text-sm">{explanation.rendered_title}</span>
            <Badge variant="secondary">{explanation.classification_code}</Badge>
            <Badge variant="outline">{explanation.catalog_version}</Badge>
          </div>
          <p className="text-foreground leading-relaxed">{explanation.rendered_summary}</p>
          <ul className="list-disc pl-5 space-y-1 text-foreground-muted">
            {explanation.rendered_details.map((d, i) => (
              <li key={i}>{d}</li>
            ))}
          </ul>
          <div className="rounded bg-surface-muted/60 p-2 text-[11px] text-foreground-muted flex items-start gap-1.5">
            <Info className="size-3.5 mt-0.5 shrink-0" />
            <span>{explanation.limitations.join(' ')}</span>
          </div>
        </div>
      )}
    </Card>
  );
}
