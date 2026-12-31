# CREDORA Design System (`DESIGN.md`)

## 1. Visual Direction
Modern institutional fintech interface with a restrained editorial hierarchy: high information clarity, crisp tabular financial figures, flat surface separation (hairline borders and spacing over nested cards), and static-by-default interaction.

## 2. Typography
- **Primary Sans:** `IBM Plex Sans` (weights 400, 500, 600, 700), `Noto Sans Devanagari` fallback for Hindi (`hi`).
- **Monospace / Financial Numerals:** `IBM Plex Mono` (`font-variant-numeric: tabular-nums`) for currency amounts, ratios, IDs, and confidence intervals.
- **Hierarchy & Floor:**
  - Minimum functional UI text: `11px` (`text-xs` = `12px` preferred for labels/badges/table cells).
  - Body text: `14px` (`text-sm`) with `text-wrap: pretty`.
  - Section headings: `16px–20px` semibold; page titles: `22px–28px` bold.

## 3. Color & Semantic Tokens
- **Light Mode:** Background `#F7F8FA`, Surface `#FFFFFF`, Elevated `#F1F4F9`, Primary `#3B288A` (deep institutional indigo), Text `#0F172A` / `#334155` / `#475569`.
- **Dark Mode:** Background `#090A0D`, Surface `#111318`, Elevated `#181B22`, Primary `#F8FAFC` (crisp high-contrast), Text `#F8FAFC` / `#CBD5E1` / `#94A3B8`.
- **Semantic Statuses:**
  - Success / Affordable / Feasible: `#059669` (light) / `#34D399` (dark)
  - Warning / Moderate / Insufficient Evidence: `#D97706` (light) / `#FBBF24` (dark)
  - Critical / Infeasible / Unaffordable: `#DC2626` (light) / `#F87171` (dark)

## 4. Surfaces, Cards & Anti-Patterns Removed
- **No nested cards:** Flatten inner containers using `divide-y divide-border`, hairline borders, and spacing.
- **No decorative brand artwork:** Use a clean `CREDORA` typographic wordmark without icon boxes, `AI` pills, or taglines.
- **No pulsing status dots, eyebrow chips, or decorative SVG waves.**
- **Motion:** Static by default; subtle `150ms` state transitions only; `prefers-reduced-motion` disables all non-essential motion.

## 5. Data Visualization & Tables
- Recharts tooltips use `var(--popover)` background, `var(--border)` border, and `var(--popover-foreground)` text with `cursor={{ fill: 'var(--accent)' }}`.
- Tables use `tabular-nums`, sticky/clear uppercase headers (`11px–12px`), and clean horizontal scroll wrappers only when needed.
