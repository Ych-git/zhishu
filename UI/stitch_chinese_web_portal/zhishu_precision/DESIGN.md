---
name: Zhishu Precision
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
  on-surface-variant: '#414755'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#727786'
  outline-variant: '#c1c6d7'
  surface-tint: '#0059c7'
  primary: '#0057c2'
  on-primary: '#ffffff'
  primary-container: '#006ef2'
  on-primary-container: '#fefcff'
  inverse-primary: '#afc6ff'
  secondary: '#006a61'
  on-secondary: '#ffffff'
  secondary-container: '#86f2e4'
  on-secondary-container: '#006f66'
  tertiary: '#4b41e1'
  on-tertiary: '#ffffff'
  tertiary-container: '#645efb'
  on-tertiary-container: '#fffbff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d9e2ff'
  primary-fixed-dim: '#afc6ff'
  on-primary-fixed: '#001a43'
  on-primary-fixed-variant: '#004398'
  secondary-fixed: '#89f5e7'
  secondary-fixed-dim: '#6bd8cb'
  on-secondary-fixed: '#00201d'
  on-secondary-fixed-variant: '#005049'
  tertiary-fixed: '#e2dfff'
  tertiary-fixed-dim: '#c3c0ff'
  on-tertiary-fixed: '#0f0069'
  on-tertiary-fixed-variant: '#3323cc'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
  client-accent: '#1677ff'
  engineer-accent: '#0d9488'
  admin-accent: '#334155'
  status-urgent: '#ef4444'
  status-success: '#22c55e'
  status-warning: '#f59e0b'
  bg-sidebar: '#0f172a'
  border-subtle: '#e2e8f0'
typography:
  headline-lg:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  headline-md:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  title-sm:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-base:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 22px
  body-sm:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 20px
  label-caps:
    fontFamily: Inter, Microsoft YaHei
    fontSize: 12px
    fontWeight: '700'
    lineHeight: 16px
    letterSpacing: 0.05em
  numeric-data:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  base: 4px
  gap-xs: 8px
  gap-sm: 12px
  gap-md: 16px
  gap-lg: 24px
  sidebar-width: 240px
  toolbar-height: 64px
---

## Brand & Style

The design system is engineered for the **Zhishu Precision (智枢)** after-sales ecosystem. It embodies a **Professional/Modern** aesthetic, prioritizing utility and clarity over decorative flair. The brand personality is "Quiet, Efficient, and Authoritative," acting as a silent partner that empowers users to resolve complex technical issues through structured data.

The visual style is characterized by:
- **High Information Density:** Optimized layouts that reduce scrolling and keep critical work order data "above the fold."
- **Functional Hierarchy:** Using structural lines and tonal shifts rather than shadows or vibrant gradients to define depth.
- **Contextual Adaptation:** A "Three-Terminal" approach where the UI adjusts its accent profile based on the logged-in persona (Client, Engineer, or Admin) to provide instant environmental awareness.

## Colors

The palette uses a **Role-Based Accent System** to anchor the user experience within the specific terminal. 

- **Client Side:** Utilizes the primary #1677ff blue, evoking trust and corporate reliability.
- **Engineer Side:** Shifts to a teal/green #0d9488 palette, symbolizing productivity, movement, and technical precision.
- **Admin Side:** Employs deep indigo and slate #334155 to maintain a serious, high-level management atmosphere.

**Functional Color Logic:**
- **Status Tags:** Use high-saturation fills with low-opacity backgrounds for maximum legibility in data tables.
- **Surface Neutrals:** Pure white (#FFFFFF) is reserved for the main work area, while a very light gray (#F8FAFC) defines auxiliary panels and gutters to reduce eye strain during long-term use.

## Typography

This design system utilizes a clean, humanist sans-serif stack led by **Inter**, paired with **Microsoft YaHei** for optimized Chinese character rendering. 

- **Readability:** The base body size is set to 14px to accommodate the density of technical work orders. 
- **Numeric Clarity:** Price points, Ticket IDs, and Time Stamps utilize the Inter font specifically for its tabular numeric features, ensuring alignment in data tables.
- **Hierarchical Contrast:** Section headers use semi-bold weights to stand out against body text without requiring excessive size increases, maintaining a compact tool layout.

## Layout & Spacing

The layout follows a **Fixed-Fluid Hybrid** model optimized for professional workstations. 

- **Structure:** A persistent **Left Navigation** (240px) provides global orientation, while a **Top Toolbar** (64px) handles contextual actions and breadcrumbs.
- **Main Content Area:** Uses a fluid grid with a 12-column layout. In "Admin" and "Engineer" detail views, the content area often splits into a 70/30 ratio (Main Form / AI-Knowledge Sidebar) to avoid context switching.
- **Spacing Rhythm:** Based on a 4px scale. Data tables use a "Compact" vertical padding (8px) to maximize visible rows, while forms use a "Standard" padding (16px) for touch-target safety on tablet terminals.
- **Breakpoints:**
  - **Desktop (1440px+):** Full multi-panel view.
  - **Tablet (1024px):** Sidebars become collapsible drawers.
  - **Mobile (390px):** Single column stack with simplified "Phase Rail."

## Elevation & Depth

This design system rejects deep shadows in favor of **Tonal Layering** and **Structural Outlines**.

- **Z-Index Strategy:**
  - **Level 0 (Background):** Light gray (#F8FAFC) page background.
  - **Level 1 (Cards/Work Area):** Pure white with a 1px border (#E2E8F0). No shadow.
  - **Level 2 (Modals/Popovers):** Pure white with a very soft, high-diffusion shadow (0px 4px 20px rgba(0,0,0,0.08)) to indicate temporary interaction.
- **Dividers:** Use hairline 1px borders to separate table headers from data rows. Avoid using color blocks to separate content; use negative space and thin lines to maintain a "technical blueprint" feel.

## Shapes

The shape language is **Soft** (4px / 0.25rem). This subtle rounding provides a modern touch while maintaining the professional rigidity expected of an industrial service platform.

- **Buttons & Inputs:** Consistent 4px radius.
- **Status Tags:** Use a "Pill" shape (999px) only for status indicators (e.g., "In Progress") to visually distinguish them from clickable buttons.
- **Work Order Stage Track:** Circular nodes (12px) connected by 2px solid lines, creating a clear "rail" metaphor.

## Components

### Work Order Stage Track (工单阶段轨道)
The signature component of the system.
- **Active State:** Node filled with the persona's accent color; label in semi-bold.
- **Completed State:** Node with a checkmark icon; line connecting to the next node is solid primary color.
- **Pending/Future:** Dashed line with a hollow gray node.

### Data Tables
- **Header:** Light gray background (#F1F5F9) with uppercase labels.
- **Row Hover:** Shift background to #F8FAFC to indicate interactivity.
- **Status Tags:** Background-color at 10% opacity of the status color, with 100% opacity text for high contrast.

### Input Fields & Buttons
- **Inputs:** 1px border (#CBD5E1). On focus, use a 2px "glow" or border shift to the persona-specific accent color.
- **Buttons:** Primary buttons use solid fills. Secondary buttons use ghost styles (border + text) to avoid visual clutter in data-heavy screens.

### AI Knowledge Sidebar (Engineer Terminal)
- **Styling:** Uses a slightly darker background shade or a subtle border-left to visually separate AI-generated suggestions from the official work order form.