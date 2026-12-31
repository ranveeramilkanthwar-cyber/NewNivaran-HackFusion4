---
name: "NewNivaran Civic-Tech"
description: "Modern civic-tech design system for NewNivaran AI grievance redressal, inspired by Linear, Apple Wallet, Stripe, and WhatsApp."
---

## Overview

NewNivaran replaces cluttered legacy government portals with a calm, high-trust civic-tech interface inspired by Linear, Apple Wallet, Stripe, and WhatsApp. Citizens experience zero-friction multilingual voice and text intake in Marathi, Hindi, and English, while department officers work inside a crisp, explainable AI triage workbench.

The visual direction is **Modern Civic Minimalism**: generous off-white mint canvas (`#F7FAF9`), crisp white cards (`#FFFFFF`) framed by subtle `#E2ECE9` hairline borders, deep slate-teal ink (`#0F292E`), and a decisive primary brand teal (`#0A8F83`) reserved for primary actions and active navigation.

## Colors

The palette anchors on Brand Teal (`#0A8F83`) and deep slate text (`#0F292E`) over a soft mint-white canvas (`#F7FAF9`). Semantic status hues—Urgent Coral (`#E76F51`), Warning Amber (`#D97706`), and Success Emerald (`#059669`)—carry meaning strictly for sensitive identity-masking, SLA breach risk, and resolved states, never for decoration.

- **Primary Brand Teal:** Core actions, active nav states, and primary CTAs.
- **Soft Teal Surface:** Subtle active pill backgrounds, hover states, and info callouts.
- **Urgent / Sensitive:** Identity-hiding vaults, mandatory human gates, and high-risk SLA alerts.
- **Warning / SLA Risk:** Pre-breach radar warnings and low-confidence review flags.
- **Success / Closed:** Verified resolutions, SLA compliance, and completed pipeline steps.

```yaml
colors:
  primary: "#0A8F83"
  on-primary: "#161616"
  primary-highlight: "#2A9D8F"
  primary-container: "#E8F6F4"
  on-primary-container: "#003732"
  surface: "#F7FAF9"
  on-surface: "#0F292E"
  surface-card: "#FFFFFF"
  on-surface-card: "#0F292E"
  surface-variant: "#EDF2F0"
  on-surface-variant: "#526B70"
  outline: "#E2ECE9"
  outline-strong: "#BCC9C6"
  urgent: "#E76F51"
  on-urgent: "#2C2C2C"
  urgent-container: "#FDF0ED"
  on-urgent-container: "#591D03"
  warning: "#D97706"
  on-warning: "#2A2A2A"
  warning-accent: "#E9C46A"
  warning-container: "#FEF7E6"
  on-warning-container: "#593300"
  success: "#059669"
  on-success: "#1C1C1C"
  success-container: "#ECFDF5"
  on-success-container: "#003726"
  dark-slate: "#0F292E"
  on-dark-slate: "#FFFFFF"
```

## Typography

**Plus Jakarta Sans** leads display and section headings with friendly geometric precision, paired with **Inter** for dense officer tables, metadata, and conversational UI. **JetBrains Mono** renders ticket IDs (`GRV-00801`), H3 geo-cells, confidence scores, and audit hashes with `tabular-nums`. Every screen loads **Noto Sans Devanagari** alongside the Latin fonts so Marathi and Hindi scripts render crisply.

```yaml
typography:
  display-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 52px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 30px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.4px
  headline-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.2px
  title-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  indic-md:
    fontFamily: "Noto Sans Devanagari"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop officer workspaces use a persistent `260px` left sidebar paired with a fluid main canvas (`max-w-[1400px]`, `24px`–`32px` outer padding). Citizen-facing pages center content inside a `1200px` max-width container with generous whitespace. All spacing follows a strict `4px` / `8px` rhythm.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **Low-Contrast Outlines** (`1px solid #E2ECE9`) over a tinted `#F7FAF9` canvas rather than heavy drop shadows. Elevated cards (`#FFFFFF`) use a whisper-soft ambient shadow (`0 1px 3px rgba(15, 41, 46, 0.04)`) and never stack more than two nested card levels.

## Shapes

Friendly, approachable geometry: major cards and panels use `16px` (`rounded-lg`), buttons and form inputs use `12px` (`rounded-md`), and status badges, language switchers, and search bars use full pill radii (`9999px`).

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Interactions feel crisp and immediate, like Linear and Apple Wallet. Button presses and tab switches resolve within `150ms`, while drawers and modals decelerate smoothly over `250ms`. Nothing loops purely for decoration; only active voice-recording indicators animate continuously.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 250ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Clear, respectful, and transparent. Plain-spoken civic language for citizens ("Your complaint is with Public Works") and precise, auditable terminology for officers ("Policy Gate: Mandatory Human Review").
- **Capitalisation:** Sentence case for headings and body copy; Title Case for navigation items, button labels, and status pills.
- **Button labels:** Action-verb phrases naming the exact outcome ("Confirm & Submit Ticket", "Request Audited Unmask", "Escalate to Supervisor").
- **AI Transparency:** Every AI-generated summary, prediction, or image assessment carries an explicit `AI-Generated • Unverified` pill so neither citizens nor officers mistake model output for final human authority.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`

## Do's and Don'ts

- **Do** use `#F7FAF9` canvas, `#FFFFFF` cards with `#E2ECE9` borders, and `#0A8F83` teal for primary actions.
- **Do** display `GRV-XXXXX` IDs, H3 cells, and confidence scores in `JetBrains Mono` with `tabular-nums`.
- **Do** label AI summaries and predictions with `AI-Generated • Unverified`.
- **Don't** use legacy government tables, Times New Roman, or boxy blue-and-yellow banners.
- **Don't** expose exact citizen PII or addresses on public or district-wide analytics maps.
