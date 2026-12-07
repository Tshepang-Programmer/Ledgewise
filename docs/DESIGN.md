# Ledgewise design specification

Last updated 2026-12-06. This is the rule book for every screen. Colour values here are a snapshot: **`frontend/src/index.css` is the source of truth**.

## Product goal
Ledgewise makes personal finances easy to understand and manage. It should feel like a calm, clear, trustworthy fintech companion, not accounting software crowded with charts and figures.

## Principles
1. **Clean by default.** Show only the most important information when a page opens.
2. **Interactive.** People can click, expand, filter, search and explore. Summaries respond to period selectors and filters in place.
3. **Progressive disclosure.** Details, filters, explanations and advanced controls appear when asked for.
4. **Contextual actions.** Show an action where it applies (Restore on an archived row, Add subcategory on an active one) and keep rare actions in menus or editors.
5. **Personalised.** Let people decide what matters to them, and remember it: theme, expanded sections, filters, and later section order and density.
6. **Consistent navigation.** The main navigation stays in one place so people know where they are.
7. **Accessible.** Readable type, clear labels, keyboard-operable controls, visible focus states, sufficient contrast. Never rely on colour alone for status.

A good test for any new screen: what is the smallest amount of information it can show on open, and how does the user ask for more?

## Visual identity
Both themes share the Ledgewise brand and emerald accent, but each is designed deliberately, not by inverting colours.
- **Dark:** deep navy foundation, slightly lighter navy surfaces, soft contrast, emerald highlights. Avoid harsh white-on-black and large areas of saturated green.
- **Light:** bright, spacious, white surfaces, subtle neutral borders, restrained green highlights, generous whitespace.
- Use emerald selectively (primary buttons, active navigation, selected tabs, progress, positive indicators), not everywhere.
- Font: Inter (self-hosted via `@fontsource-variable/inter`).

### Tokens
| Token | Light | Dark |
|---|---|---|
| `--color-background` | `#ffffff` | `#0b1220` |
| `--color-background-secondary` | `#f8fafc` | `#111c2e` |
| `--color-surface` | `#ffffff` | `#162338` |
| `--color-surface-elevated` | `#ffffff` | `#1c2b42` |
| `--color-input` | `#ffffff` | `#0b1220` |
| `--color-primary` | `#047857` | `#10b981` |
| `--color-primary-hover` | `#065f46` | `#34d399` |
| `--color-primary-bright` | `#059669` | `#34d399` |
| `--color-primary-soft` | `#ecfdf5` | `rgb(16 185 129 / 12%)` |
| `--color-on-primary` | `#ffffff` | `#04130d` |
| `--color-text-primary` | `#172b3a` | `#f8fafc` |
| `--color-text-secondary` | `#64748b` | `#a7b4c8` |
| `--color-text-muted` | `#94a3b8` | `#718096` |
| `--color-border` | `#e2e8f0` | `#26364c` |
| `--color-border-strong` | `#cbd5e1` | `#3a4d68` |
| `--color-success` | `#047857` | `#34d399` |
| `--color-danger` | `#dc2626` | `#f87171` |
| `--color-focus-ring` | `rgb(5 150 105 / 35%)` | `rgb(16 185 129 / 40%)` |

Radii: `--radius-sm` 6px, `--radius-md` 10px, `--radius-lg` 16px. Cards use `--shadow-card`.

**Rules:** never hard-code a colour in a component; read a token. Light-mode text on green uses `--color-primary` (`#047857`); `--color-primary-bright` is for charts and progress bars only. Use secondary text for hints; muted is for placeholders and decoration. See D10 in `DECISIONS.md` for why.

### Charts
Emerald for the primary series; muted blue and teal for secondary series; soft grey gridlines; dark tooltips in dark mode; clear legends; no unnecessary gradients. Charts respect the active theme.

## Theme control
Light, Dark and System. Remember the choice between visits. System follows the device until the user picks a theme (it is the default). Applied through `<html data-theme>`. The control is a single button that cycles light, dark, system, with a sun, moon or monitor icon and the label "Appearance". It is available on authentication screens and in Settings.

## Layout and navigation
After sign-in: a persistent sidebar with the Ledgewise brand and a static "Personal" label (no workspace switching until Phase 9). Primary navigation, always icon plus text:

1. Dashboard
2. Transactions
3. Payment Planner
4. Categories
5. Budgets
6. Savings Goals
7. Analytics

Settings and Profile sit in a quieter lower area. The active section is clearly marked. The account menu has logout. On narrow screens the sidebar becomes a drawer or bottom navigation, and the page title and its main action stay reachable.

## Page guidance
- **Sign in and register:** focused card, one headline, short copy, compact form. Inline validation beside fields, entered values preserved, clear submit state. Register explains the minimum password length. Optional brand panel on large screens, never competing with the form.
- **Dashboard:** a short overview, not an analytics wall. Welcome heading and period; income, expenses and available balance; one spending overview with a period selector; recent transactions; a few shortcuts. Helpful empty state with a next action instead of empty charts.
- **Transactions:** the list is the focus. Prominent Add Transaction, readable amounts and dates, lightweight filters opened on demand, clear income/expense labels (not colour alone), actions next to each row. Stacked list on small screens.
- **Payment Planner:** see below.
- **Categories:** see below.
- **Budgets:** per-period overview with name, spent, limit, progress indicator and a status label as well as colour. Open a budget for its transactions. Create and edit in a focused dialog.
- **Savings goals:** goal cards with target, saved and progress. Contribution history lives in the goal detail.
- **Analytics:** the place for depth. Choose a period, inspect one focused chart at a time, with a short text explanation. Don't duplicate it on the dashboard.
- **Settings and Profile:** grouped sections (account, security, theme), focused forms, explicit save feedback.

## Payment Planner screen
- **On open:** the upcoming and overdue payments only, grouped Overdue, Due soon, Later. Each row shows the name, due date, planned amount and a Mark paid action. Overdue is shown with a label, not colour alone.
- **Mark paid:** a small dialog confirming the actual amount and date (pre-filled with the planned ones). This creates a transaction. A payment can also be skipped.
- **Plans:** reached from a Plans view or "Manage plans", not mixed into the main list. Each plan shows its schedule, payments completed, amount actually paid and next due date. The remaining payment count appears only for plans with an end date; ongoing bills show counts for a selected period.
- **Debt plans:** open for balance, current rate and rate-change history (each change has an effective date).
- **Projections:** open on request, never shown by default. They compare reducing the remaining term with reducing the future instalment, labelled as estimates with their assumptions listed beside the result.
- **Investment contributions:** listed like bills. Growth projections are not part of the prototype.

## Categories screen
Four sections: Income, Expenses, Debt, Investments, each with its name and a count. Mockups: https://claude.ai/artifact/XfVp7B9SX2P7Yv5nfBfM99 (dark, light and edit dialog).
- **On open:** the four sections, top-level categories only, subcategories collapsed, archived hidden. Search, an Active/Archived/All filter, Expand all and New category are in the header.
- **On request:** hover or focus a row to reveal reorder, edit, add subcategory and archive. Archived rows offer Restore. The edit dialog holds name, parent, read-only section, icon, colour, description, and Archive.
- **Archive and restore:** archiving a parent archives its subcategories, and the confirmation says how many. Restoring a parent restores them all.
- **Delete:** only archived categories without subcategories. If transactions use the category, offer a choice: delete those transactions too (show the count and ask for a typed confirmation) or keep them as Uncategorised.
- **Icons** are stored as one of 12 keys: `cart`, `home`, `car`, `heart`, `book`, `film`, `shield`, `lightning`, `briefcase`, `credit-card`, `dollar`, `tag`.
- **Colours** are stored as one of 9 keys: `emerald`, `blue`, `violet`, `amber`, `rose`, `teal`, `orange`, `sky`, `indigo`. The mockup used a single hex per key; in 2.4 define a token per theme (for example `--cat-amber`) and check each against its surface for contrast.

## Interaction and feedback
- Buttons and links say what they do.
- Inline validation near the field, with messages that explain how to recover.
- Always show loading, success and empty states.
- Confirm destructive actions, with Cancel easy to find.
- Subtle motion only to clarify state changes; honour `prefers-reduced-motion`.

## Responsive behaviour
Small screens are first-class: reachable primary actions, no horizontal overflow, comfortable touch targets, single-column reflow. Dense tables become stacked, labelled rows. The information hierarchy is the same at every size.

## Prototype scope
Build a working personal finance prototype: auth, the signed-in shell, the dashboard overview and the phased category experience. No enterprise workspaces or approval workflows yet. This document describes intended behaviour; it does not mean every area exists.
