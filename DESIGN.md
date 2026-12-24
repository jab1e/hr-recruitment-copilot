---
version: alpha
name: Warm Alabaster & Deep Forest Teal
description: Calm, tactile, editorial People-Ops workspace for HR Recruitment Copilot.
colors:
  primary: "#0F766E"
  primary-hover: "#115E59"
  primary-subtle: "#F0FDFA"
  primary-dark-accent: "#2DD4BF"
  canvas-light: "#F6F5F1"
  surface-light: "#FFFFFF"
  subtle-light: "#F1F0EB"
  border-light: "#E5E4DE"
  border-strong-light: "#D6D4CC"
  ink-primary: "#171715"
  ink-secondary: "#57564F"
  ink-muted: "#6E6D66"
  canvas-dark: "#0D1014"
  surface-dark: "#151921"
  subtle-dark: "#1B202B"
  border-dark: "#252C3A"
  border-strong-dark: "#343D4F"
  ink-dark-primary: "#F2F4F7"
  ink-dark-secondary: "#9AA3B2"
  ink-dark-muted: "#7C8594"
  semantic-positive: "#047857"
  semantic-warning: "#B45309"
  semantic-danger: "#B91C1C"
typography:
  h1:
    fontFamily: Plus Jakarta Sans
    fontSize: 1.5rem
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  h2:
    fontFamily: Plus Jakarta Sans
    fontSize: 1.125rem
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "-0.015em"
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 0.875rem
    fontWeight: 400
    lineHeight: 1.5
  label-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 0.75rem
    fontWeight: 500
    lineHeight: 1.4
  mono-code:
    fontFamily: IBM Plex Mono
    fontSize: 0.75rem
    fontWeight: 500
    lineHeight: 1.4
rounded:
  sm: 6px
  md: 8px
  lg: 12px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "#FFFFFF"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
    padding: 8px
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "#FFFFFF"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
    padding: 8px
  button-secondary:
    backgroundColor: "{colors.surface-light}"
    textColor: "{colors.ink-primary}"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
    padding: 8px
  button-secondary-dark:
    backgroundColor: "{colors.surface-dark}"
    textColor: "{colors.ink-dark-primary}"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
    padding: 8px
  surface-card:
    backgroundColor: "{colors.surface-light}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.lg}"
    padding: 20px
  surface-card-dark:
    backgroundColor: "{colors.surface-dark}"
    textColor: "{colors.ink-dark-primary}"
    rounded: "{rounded.lg}"
    padding: 20px
  nav-active-light:
    backgroundColor: "{colors.primary-subtle}"
    textColor: "{colors.primary-hover}"
    typography: "{typography.body-md}"
    rounded: "{rounded.sm}"
    padding: 8px
  nav-active-dark:
    backgroundColor: "{colors.subtle-dark}"
    textColor: "{colors.primary-dark-accent}"
    typography: "{typography.body-md}"
    rounded: "{rounded.sm}"
    padding: 8px
  badge-subtle-light:
    backgroundColor: "{colors.subtle-light}"
    textColor: "{colors.ink-secondary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.sm}"
    padding: 4px
  badge-subtle-dark:
    backgroundColor: "{colors.subtle-dark}"
    textColor: "{colors.ink-dark-secondary}"
    typography: "{typography.label-sm}"
    rounded: "{rounded.sm}"
    padding: 4px
---

## Overview

HR Recruitment Copilot uses a calm, tactile, editorial People-Ops visual language built on Warm Alabaster surfaces and Deep Forest Teal accents. The interface prioritizes scannability, data legibility, and low visual noise for daily recruiting, HR administration, and governance workflows.

Key principles:
- Restraint over decoration: color carries semantic meaning, never ornamental gradients or glow effects.
- Editorial hierarchy: crisp typography, warm neutral hairlines, and generous breathing room replace heavy boxed chrome.
- Structured data clarity: tabular numerals align KPIs and tables; monospace type isolates candidate codes, timestamps, and audit identifiers.

## Colors

### Brand Scale (Deep Forest Teal)

Defined under `theme.extend.colors.brand` in `frontend/tailwind.config.js`:

| Token | Hex | Intended Use |
|-------|-----|--------------|
| `brand-50` | `#F0FDFA` | Subtle active nav tint, info banners (light) |
| `brand-100` | `#CCFBF1` | Hover fill on light brand chips |
| `brand-200` | `#99F6E4` | Hairline border on brand callouts |
| `brand-300` | `#5EEAD4` | Dark mode soft highlight |
| `brand-400` | `#2DD4BF` | Dark mode accent text and active indicators |
| `brand-500` | `#14B8A6` | Focus rings and subtle drag highlights |
| `brand-600` | `#0F766E` | Primary buttons, active left rail indicator, primary links |
| `brand-700` | `#115E59` | Primary button hover, high-contrast brand text on light |
| `brand-800` | `#134E4A` | Active pressed state, high-contrast banner text |
| `brand-900` | `#0B3B38` | Deep teal surface emphasis |
| `brand-950` | `#042F2E` | Dark mode tinted containers |

### Light Mode Surfaces & Ink

- **Canvas (`#F6F5F1`):** Warm alabaster page background.
- **Elevated Card (`#FFFFFF`):** Primary workspace cards, sidebar, drawers, and modals.
- **Subtle Tint (`#F1F0EB`):** Table headers, hover fills, secondary pill backgrounds, and quiet callouts.
- **Hairline Border (`#E5E4DE`):** Default card outlines, section dividers, and table rows.
- **Strong Border (`#D6D4CC`):** Form inputs, secondary buttons, and interactive dropzones.
- **Primary Ink (`#171715`):** Headings, primary values, and active labels.
- **Secondary Ink (`#57564F`):** Supporting copy, table metadata, and inactive navigation items.
- **Muted Ink (`#6E6D66`):** Placeholders, timestamps, and tertiary captions.

### Dark Mode Surfaces & Ink (`html.dark`)

- **Canvas (`#0D1014`):** Deep neutral slate-charcoal background.
- **Elevated Card (`#151921`):** Raised panels, sidebar, header, drawers, and modals.
- **Subtle Tint (`#1B202B`):** Hover states, table headers, and inset sections.
- **Hairline Border (`#252C3A`):** Subtle container edges and dividers.
- **Strong Border (`#343D4F`):** Form controls and secondary button borders.
- **Primary Ink (`#F2F4F7`):** Primary text and KPI numbers.
- **Secondary Ink (`#9AA3B2`):** Supporting labels and inactive navigation items.
- **Muted Ink (`#7C8594`):** Captions and placeholders.
- **Accent Text (`#2DD4BF`):** High-contrast brand text on dark surfaces.

## Typography

- **UI & Headings:** `Plus Jakarta Sans` (weights 400, 500, 600, 700), loaded non-blocking in `frontend/index.html` with `preconnect` and `display=swap`. Fallback stack: `ui-sans-serif, system-ui, sans-serif`.
- **Structured Identifiers:** `IBM Plex Mono` (weights 400, 500, 600) strictly for candidate anonymous codes (`anon_code`), batch IDs, audit actions, timestamps, and numeric scores. Never use monospace for decorative headings or marketing copy.
- **Tabular Figures:** Apply `tabular-nums` to all KPI metrics, counts, percentages, rubric weights, and numeric table columns so values align vertically during updates.

## Layout

- **App Shell:** Persistent left sidebar (`w-60 hidden lg:flex`) paired with a compact 56px (`h-14`) top utility bar and centered workspace canvas (`max-w-7xl`).
- **Sidebar Grouping:** Navigation links are organized quietly into three functional groups:
  1. `Rekrutmen`: Lowongan, Policy Copilot, People Analytics
  2. `Operasional SDM`: Karyawan, Cuti, and (HR Admin only) Surat HR, Onboarding
  3. `Tata Kelola`: (HR Admin only) Kepatuhan, Pengaturan
- **Mobile Drawer:** Rendered conditionally (`{mobileOpen && <nav aria-label="Menu Navigasi Mobile">...}`) so desktop and mobile DOM never produce duplicate links. Closes on route change, backdrop click, or `Escape` (returning focus to `button[aria-label="Buka Menu Navigasi"]`).
- **Spacing Rhythm:** Prefer `gap-4` / `gap-6` and horizontal hairline dividers (`divide-y`) rather than wrapping every subsection in its own bordered card.

## Elevation & Depth

Three subtle shadow tokens defined in `frontend/tailwind.config.js`:

- `shadow-card`: `0 1px 2px rgba(23, 23, 21, 0.04), 0 1px 3px rgba(23, 23, 21, 0.02)`
- `shadow-card-hover`: `0 4px 12px rgba(23, 23, 21, 0.06), 0 1px 3px rgba(23, 23, 21, 0.03)`
- `shadow-drawer`: `-8px 0 32px rgba(23, 23, 21, 0.12)`

Motion primitives defined in `frontend/src/index.css`:

- `.page-enter`: 200ms `cubic-bezier(0.22, 1, 0.36, 1)` fade + 4px `translateY`.
- `.drawer-enter`: 220ms `cubic-bezier(0.22, 1, 0.36, 1)` slide-in from the right.
- `.modal-enter`: 180ms `cubic-bezier(0.22, 1, 0.36, 1)` fade + scale `0.98` to `1`.
- All motion honors `@media (prefers-reduced-motion: reduce)`.

## Shapes

- Cards and primary containers: `rounded-xl` (12px).
- Buttons, inputs, selects, and navigation rows: `rounded-lg` (8px) or `rounded-md` (6px).
- Semantic status badges and score pills: `rounded-full` or `rounded-md` with tight padding (`px-2 py-0.5`).

## Components

- `.surface-card`: Elevated white surface (`#FFFFFF`) with `#E5E4DE` hairline border and `shadow-card` (dark: `#151921` with `#252C3A` border).
- `.btn-primary`: Deep Forest Teal (`brand-600`) primary action button with white ink, `brand-700` hover, and `brand-500` focus ring.
- `.btn-secondary`: Tactile neutral button with `#D6D4CC` border and `#F1F0EB` hover tint (dark: `#151921` with `#343D4F` border and `#1B202B` hover).
- **CandidateDrawer:** Slide-over inspection panel using `.drawer-enter`, Escape-to-close keyboard handling, monospace `anon_code`, `tabular-nums` scores, and flattened hairline sections.
- **UploadZone:** Tactile dashed dropzone with `brand-*` drag feedback and a clean bottom progress strip without nested wrapper chrome.

## Do's and Don'ts

### Do
- Use `brand-*` utilities for all primary interactive accents and active states.
- Use `stone-*` or the documented hex surface tokens for warm neutrals.
- Keep focus outlines crisp (`focus-visible:ring-2 focus-visible:ring-brand-500`).
- Separate related blocks inside a card with `border-t` or `divide-y` hairlines.
- Preserve exact accessible labels and Playwright E2E selectors across navigation, login, and theme controls.

### Don't
- Do not use `indigo-*` utilities anywhere in the frontend.
- Do not use blue-purple AI gradients (`bg-gradient-to-*`), glassmorphism (`backdrop-blur`), or glowing/pulsing indicators (`animate-pulse`, `animate-ping`, `animate-bounce`).
- Do not nest bordered cards inside bordered cards.
- Do not use emojis, em dashes, or decorative comment banners (`// ----` or `/* ---- */`) in UI copy or source files.
