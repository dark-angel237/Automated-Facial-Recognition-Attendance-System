---
name: AFRAS Design System
colors:
  surface: '#f8f9ff'
  surface-dim: '#cbdbf5'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e5eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d3e4fe'
  on-surface: '#0b1c30'
  on-surface-variant: '#444651'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#757682'
  outline-variant: '#c5c5d3'
  surface-tint: '#4059aa'
  primary: '#00236f'
  on-primary: '#ffffff'
  primary-container: '#1e3a8a'
  on-primary-container: '#90a8ff'
  inverse-primary: '#b6c4ff'
  secondary: '#4b41e1'
  on-secondary: '#ffffff'
  secondary-container: '#645efb'
  on-secondary-container: '#fffbff'
  tertiary: '#4b1c00'
  on-tertiary: '#ffffff'
  tertiary-container: '#6e2c00'
  on-tertiary-container: '#f39461'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dce1ff'
  primary-fixed-dim: '#b6c4ff'
  on-primary-fixed: '#00164e'
  on-primary-fixed-variant: '#264191'
  secondary-fixed: '#e2dfff'
  secondary-fixed-dim: '#c3c0ff'
  on-secondary-fixed: '#0f0069'
  on-secondary-fixed-variant: '#3323cc'
  tertiary-fixed: '#ffdbcb'
  tertiary-fixed-dim: '#ffb691'
  on-tertiary-fixed: '#341100'
  on-tertiary-fixed-variant: '#773205'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.04em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.02em
  headline-sm:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
  label-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.05em
  mono-sm:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  base: 4px
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
  3xl: 64px
  container-max: 1440px
  gutter: 24px
---

## Brand & Style
The design system for AFRAS is built on a foundation of **Corporate Modernism** with a distinct technical edge. It balances the high-stakes security of facial recognition technology with the approachability of a premium SaaS product. 

The aesthetic draws inspiration from developer-centric tools like Linear and Vercel, prioritizing clarity, high information density without clutter, and a rigorous adherence to a geometric grid. The emotional response is one of absolute reliability—the interface should feel as precise and instantaneous as the recognition technology it manages.

## Colors
The palette utilizes a high-contrast foundation for maximum legibility. **Deep Royal Blue** serves as the anchor for institutional trust, while **Vivid Indigo** is used sparingly for interactive highlights and focus states. 

The system employs a specific "Dark Mode" logic for the sidebar navigation regardless of the main content theme, creating a structural "anchor" for the user's orientation. Surface colors are strictly partitioned: `Background` for the page canvas and `Surface` for cards and floating elements to create a natural depth hierarchy.

## Typography
The system uses **Inter** for all UI and editorial copy, leveraging its high x-height for readability in data-heavy views. Headlines are set with tight tracking (`-0.02em` to `-0.04em`) to evoke a modern, engineered feel. 

For technical identifiers—such as facial signature hashes, device IDs, or log timestamps—**JetBrains Mono** is used to provide visual distinction and ensure character clarity. Label styles utilize a slightly heavier weight to maintain hierarchy at small sizes.

## Layout & Spacing
The design system employs a **Fixed-Fluid hybrid grid**. The main navigation is a fixed 280px sidebar, while the content area is fluid with a maximum width of 1440px. 

We utilize an 8pt spacing system for all spatial relationships. 
- **Desktop:** 12-column grid, 24px gutters, 32px outer margins.
- **Tablet:** 8-column grid, 16px gutters, 24px outer margins.
- **Mobile:** 4-column grid, 16px gutters, 16px outer margins.

Stack-based layouts (Auto-layout) should be the primary method for vertical spacing, using `16px` for standard element grouping and `32px` for section separation.

## Elevation & Depth
Hierarchy is established through **Tonal Layering** rather than heavy shadows. 
- **Level 0 (Base):** `#F8FAFC` background.
- **Level 1 (Surface):** `#FFFFFF` cards and containers with a 1px border (`#E2E8F0`).
- **Level 2 (Floating):** Modals and Popovers. These use the system's subtle shadow (`0 1px 3px rgba(0,0,0,0.08)`) to lift them slightly from the surface.

Avoid multi-layered shadows. Interaction depth is communicated through subtle border-color shifts (e.g., border darkening on hover) rather than increased elevation.

## Shapes
The shape language is precise and professional.
- **Cards & Modals:** 12px (`rounded-lg`) to create a soft, premium container.
- **Buttons, Inputs, & Selection Controls:** 8px (`rounded-md`) for a crisp, functional appearance.
- **Badges & Chips:** 9999px (Pill-shaped) to distinguish them from interactive buttons.
- **Avatars:** Rounded-square (8px) for facial recognition subjects, or circular for system users.

## Components

### Buttons & Inputs
- **Primary Button:** Deep Royal Blue background, white text. No gradient. 8px radius.
- **Secondary Button:** White background, 1px `#E2E8F0` border, Text Primary.
- **Input Fields:** 1px `#E2E8F0` border, 8px radius. Focus state uses a 2px Vivid Indigo ring with 0 offset.

### Navigation & Tables
- **Sidebar Nav:** Solid `#0F172A` background. Active states use `#1E3A8A` with a 3px vertical Vivid Indigo indicator on the left edge.
- **Data Tables:** No vertical lines. 1px horizontal dividers only. On hover, the entire row background shifts to `#F1F5F9`. Headers are `label-sm` in Slate Grey.

### Status Indicators
- **Chips:** Soft backgrounds (e.g., 10% opacity of the semantic color) with bold, 100% opacity text.
- **Progress Bars:** Thick (8px-12px height) with rounded caps. Use Vivid Indigo for neutral progress and semantic colors for specific states.

### Feedback & Overlays
- **Stat Cards:** Large `headline-lg` metrics with a small trend indicator (arrow + percentage) in semantic colors.
- **Slide-over Panels:** Enter from the right, occupying 400px-600px. Used for detailed record inspection (e.g., viewing a specific recognition log).
- **Toasts:** Positioned bottom-right. Minimalist design with a small semantic icon and a close button. No heavy backgrounds; use white surface with a colored left-border accent.