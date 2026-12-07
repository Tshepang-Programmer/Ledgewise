# Decisions log

One entry per decision that would be hard to guess later. Newest at the bottom. Status is **Decided**, **Open** or **Superseded**.

---

## D1. Data ownership: `user_id` now, workspaces in Phase 9
**Decided 2026-12-04.** Every user-owned table has a `user_id`. Ownership comes only from `get_current_user`, and each resource is queried through one helper that filters by owner.

- **Why:** you can't know enterprise requirements yet (who approves what, how departments nest). Designing workspaces and memberships now would be guesswork before there is one visible feature.
- **Trade-off:** Phase 9 needs a migration: add `workspace_id`, create a personal workspace per user, copy ownership across and switch queries over. The cross-user tests are the safety net.
- **Revisit:** Phase 9. The category spec originally said "workspace"; it now says "owner".

## D2. Frontend in TypeScript
**Decided.** React + Vite with `react-ts`.

- **Why:** types describe API shapes and catch mistakes early, which helps while learning React.
- **Trade-off:** more up-front typing.

## D3. Synchronous SQLAlchemy 2.x
**Decided.** Sync sessions, `Mapped` / `mapped_column` models, a `get_db` dependency.

- **Why:** simpler to learn and debug, and plenty fast for this app.
- **Trade-off:** no async database access. Revisit only if load demands it.

## D4. Password hashing with Argon2
**Decided.** Argon2 via `pwdlib`.

- **Why:** a modern, memory-hard algorithm. A dummy hash is verified when the email doesn't exist, so login timing doesn't reveal which emails are registered.

## D5. Authentication tokens
**Decided.** JWT (PyJWT, HS256), `sub` is the user ID as a string, 30 minute expiry, no refresh tokens and no revocation. The frontend keeps the token in `localStorage`.

- **Why:** simplest correct approach for a first version.
- **Trade-off:** a script injected into the page could read the token (XSS), and a stolen token works until it expires.
- **Revisit:** Phase 7 (Hardening). Move to an httpOnly cookie and consider refresh tokens.

## D6. Auth error behaviour
**Decided.** All login failures return the same 401. Emails are lowercased before storing and comparing. A duplicate email returns 409, and the database unique index is the real guard (the API catches `IntegrityError` for races).

- **Why:** different messages for "no such user" and "wrong password" would let anyone discover which emails are registered.

## D7. Another user's resource returns 404
**Decided.** Not 403.

- **Why:** a 403 confirms the ID exists. To the caller, "not yours" and "doesn't exist" should look identical.

## D8. Money
**Decided.** Integer cents, ZAR only. Never float.

- **Why:** floats cannot represent most decimal amounts exactly.
- **Revisit:** if multiple currencies are added, a currency code is stored alongside each amount.

## D9. Test setup
**Decided.** Tests run against a separate `ledgewise_test` database. Each model must be imported in `tests/conftest.py` as well as `migrations/env.py`.

- **Why:** tests never touch development data, and an unimported model silently produces a missing table.

## D10. Design tokens and accessibility deviations
**Decided.** All colours are CSS variables (`--color-*`) in `src/index.css`. Themes apply through `<html data-theme>`; System is the default.

- **Light-mode green:** buttons and links use `#047857` (about 5.5:1 against white), not the spec's `#059669` (about 3.8:1, below the 4.5:1 needed for body text). `#059669` stays available as `--color-primary-bright` for charts and progress bars.
- **Muted text:** `#94A3B8` and `#718096` fail contrast for small text, so hints use the secondary text colour and muted is for placeholders and decoration.
- **Revisit:** if you prefer the original green, change `--color-primary` in the light block.

## D11. Categories: classification, hierarchy, keys
**Decided 2026-12-04, built in Phase 2.**
- **Four classifications** (income, expense, debt, investment), stored as a non-native enum (a string with a check), so values can change without painful Postgres enum migrations.
- **`parent_id`** (self-reference) is added in the first migration, even though nesting arrives in 2.3, to avoid a second migration on a live table.
- **Colours and icons are stored as keys** from fixed sets (for example `amber`, `cart`), not hex codes or SVG paths. A key can map to a different colour per theme, so a colour is never unreadable in one of them.
- **Names are unique per owner, case-insensitively.** Top-level categories are unique on `(user_id, classification, lower(name))` where `parent_id IS NULL`; subcategories on `(user_id, parent_id, lower(name))` where `parent_id IS NOT NULL`. Two partial indexes are needed because Postgres treats NULLs as distinct. Archived categories keep their names reserved.
- **Trade-off:** keys need a lookup table in the frontend, and adding a colour is a code change rather than free input.

## D12. Personalisation storage
**Decided 2026-12-06.** Display preferences (expanded sections, filter, theme) are remembered in `localStorage` first. Server-side `user_preferences` comes in 2.4 if needed.

- **Why:** `localStorage` costs nothing now. It's per browser, so preferences won't follow you between devices; that's the trigger to move them to the database.

## D13. Deleting a category that has transactions
**Decided 2026-12-06** (replaces the snapshot idea in spec v1.1).

Deletion stays archive-first: only an archived category with no children can be deleted. If it has linked transactions, the user chooses to **delete those transactions too** or **keep them without a category**. Kept transactions have `category_id = NULL` and show as "Uncategorised" (the foreign key uses `ON DELETE SET NULL`).

- Kept transactions that were in Income or Expenses categories are classified by their sign: negative is an expense, positive is income.
- That sign rule is **not** applied automatically to kept Debt or Investment transactions. Their treatment is **open** until the transaction design in Phase 3.
- **Why:** no duplicated snapshot data, and the user stays in control.
- **Trade-off:** a kept transaction loses its category's name, icon and colour. Deleting transactions is destructive, so see D16.

## D14. Sidebar "workspace" label
**Decided 2026-12-06.** The UI spec mentions showing the current personal workspace in the sidebar. Until Phase 9 there is no workspace, so show a static "Personal" label with no switching.

## D15. Transactions store signed amounts
**Decided 2026-12-06.** `amount_cents` is signed: negative is money out, positive is money in. A categorised transaction's type follows its category's classification; an uncategorised one follows the sign rule in D13. Amounts of zero are rejected.

- **Trade-off:** a sign mistake silently flips a transaction's meaning, so tests and form validation must be strict.
- **Revisit:** Phase 3 design, together with the open Debt and Investment question.

## D16. Deleting transactions along with a category needs confirmation
**Decided 2026-12-06.** Before deleting, show how many transactions will be removed ("this will delete 43 transactions") and require a typed confirmation. The choice dialog arrives in Phase 3; in slice 2.2 only categories without transactions can be deleted.

## D17. Archive and restore cascade
**Decided 2026-12-06.** Archiving a parent archives all its descendants. Restoring a parent restores all its descendants. A child cannot be restored while its parent is archived ("restore the parent first").

- **Trade-off:** a subcategory you archived separately earlier comes back when its parent is restored. Remembering how each one was archived would need an extra flag; not worth it for now.

## D18. The Payment Planner is part of the first prototype (Phase 4)
**Decided 2026-12-06.** It follows Transactions, because marking a payment paid creates a transaction. Four slices: 4.1 bills, 4.2 debt plans, 4.3 extra-payment projections, 4.4 investment contributions. Spec in `docs/specs/payment-planner.md`.

## D19. Payment schedules are computed, not stored
**Decided 2026-12-06.** A plan stores its rule (start date, repeat pattern, optional end date, planned amount). Upcoming and overdue payments are calculated when requested. Only payments that were paid or skipped are stored. Nothing needs a background job.

- **Trade-off:** changing a plan's schedule or amount affects every future unpaid date, while past paid payments stay untouched because they are stored. Computing on each request is cheap at personal scale.
- **Revisit:** Phase 8 or later, if reminders (which need scheduled jobs) are wanted.

## D20. Debt plan maths and assumptions
**Decided 2026-12-06.**
- Interest compounds monthly (annual rate divided by 12), calculated with `Decimal` and rounded to cents each period.
- When the rate changes, the instalment is recalculated to keep the same end date by default. A per-plan setting keeps the instalment fixed and lets the term change instead. Both come from the same calculation.
- Initiation and monthly service fees are ignored. A monthly service fee can be its own bill plan.
- A repayment creates one transaction for the full amount actually paid; the plan tracks the principal and interest split.
- Projections are estimates and always list their assumptions.
- **Test vectors:** R1,000,000 at 11.75% over 240 months gives an instalment of R10,837.07; R100,000 at 12% over 12 months gives R8,884.88.
- **Trade-off:** real lenders often charge daily interest, so results drift slightly from a bank statement.
- **Revisit:** once there is a real loan to compare against.

## D21. Roadmap renumbered
**Decided 2026-12-06.** The Payment Planner is inserted as Phase 4, and every later phase moves up by one (Budgets and savings goals 5, Analytics 6, Hardening 7, Azure 8, Workspaces 9, Enterprise finance 10, Enterprise analytics 11). Earlier entries in this log were updated to the new numbers.

## D22. Mobile navigation uses the native `<dialog>` element
**Decided 2026-12-07.** Below 860px the sidebar becomes a drawer opened from a top bar, implemented with `<dialog>` and `showModal()`.

- **Why:** the browser handles the focus trap, Escape, the backdrop and returning focus. Doing that by hand (an overlay, `inert` on the page, focus tracking) is easy to get subtly wrong.
- **Trade-off:** `Sidebar` is rendered twice (a desktop copy and a drawer copy, only one visible at a time), and React state must be kept in step with the dialog's own open state.
- **Alternative rejected:** a bottom navigation bar. Seven items plus Settings is too many for one.

