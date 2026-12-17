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
- **Amended 2026-12-09, at the start of slice 2.3: nesting is limited to two levels** (a top-level category and its subcategories), not unlimited. A subcategory inherits its parent's section, and a category that has children can't become a child. This makes cycles impossible by construction. The `parent_id` column would allow deeper levels later, so lifting the limit is a rule change, not a migration.

## D12. Personalisation storage
**Decided 2026-12-06.** Display preferences (expanded sections, filter, theme) are remembered in `localStorage` first. Server-side `user_preferences` comes in 2.4 if needed.

- **Why:** `localStorage` costs nothing now. It's per browser, so preferences won't follow you between devices; that's the trigger to move them to the database.

## D13. Deleting a category that has transactions
**Decided 2026-12-06** (replaces the snapshot idea in spec v1.1).

Deletion stays archive-first: only an archived category with no children can be deleted. If it has linked transactions, the user chooses to **delete those transactions too** or **keep them without a category**. Kept transactions have `category_id = NULL` and show as "Uncategorised" (the foreign key uses `ON DELETE SET NULL`).

- Kept transactions that were in Income or Expenses categories are classified by their sign: negative is an expense, positive is income.
- ~~That sign rule is not applied automatically to kept Debt or Investment transactions.~~ **Resolved in D31 (2026-12-12):** every kept transaction is classified by its sign, with no special treatment for Debt or Investment.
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

## D23. Services flush, routers commit
**Decided 2026-12-07.** Functions in `app/services/` change the session (`add`, `flush`) but never call `commit`. The route decides when the unit of work is complete and commits once.

- **Why:** registration must create the user and the default categories in a single transaction, and a service that commits on its own would break that. A duplicate name surfaces at `flush`, where the service rolls back and raises `DuplicateCategoryError` for the router to turn into a 409.
- **Trade-off:** every route that changes data must remember to commit. Tests catch a missing one.

## D24. Default categories: provisioning and backfill
**Decided 2026-12-07.** `create_default_categories` runs inside registration and skips names the user already has, so running it twice adds nothing. Existing accounts get their defaults from `python -m scripts.provision_default_categories`, which only touches users with no categories at all.

- **Why:** the script must never recreate a default someone has deleted later (slice 2.2).
- **Also decided:** `parent_id` uses `ON DELETE RESTRICT` (a parent can't vanish while it has children), the classification has a database CHECK constraint, and icon and colour keys are validated by the API, not the database, so the sets can grow without a migration.


## D25. Category icons and colours are drawn from keys in the frontend
**Decided 2026-12-08.** `CategoryIcon` holds a map from icon key to SVG path, and CSS maps each colour key to one mid-tone that has enough contrast on both the light and dark surfaces. The tinted background is derived from the same colour with `color-mix`.

- **Why:** the API stores keys only (D11), so the look is a frontend concern and a palette change touches no data.
- **Trade-off:** one colour per key rather than a separate light and dark value. Revisit if a colour proves unreadable in a theme. An unknown key falls back to the tag icon and a neutral colour, so a key added to the API before the frontend can't break the page.

## D26. Categories screen defaults
**Decided 2026-12-08.** Income and Expenses start open, Debt and Investments start collapsed, and each section's open or closed state is remembered per browser. Rename was an inline edit on the row; **superseded in 2.4 by the edit dialog (D27)**. New categories take the default icon and colour and are changed through that dialog.

- **Why:** clean by default, with detail on request (DESIGN.md). Debt and Investments are used less often than the other two.

## D27. Categories are edited in one dialog, with a partial-update API
**Decided 2026-12-10.** The row's Edit button opens a native `<dialog>` (name, parent, icon, colour, description, Archive). `PATCH /categories/{id}` is a partial update, so "not sent" means unchanged, `parent_id: null` means "move to top level", and a blank or `null` description clears it. The dialog sends only the fields that changed. Moves must stay in the same section, go under a top-level parent that is not archived (unless the category is itself archived), and never under itself; a category with children can't become a child (two levels only).

- **Why:** one place to change everything, and the same rules enforced by the server whatever the UI offers. The dialog's parent dropdown only hides options the API would reject anyway.
- **Trade-off:** more code than an inline rename, and every edit reloads the list (a move can change order and inheritance). A moved category is appended last in its new group.

## D28. Reordering by drag and drop, using the browser's own API
**Decided 2026-12-10.** Each row has a drag handle. `PUT /categories/order` takes the complete sibling group (same parent and section, archived included) in the new order and the server validates it. Dropping on a row inserts the dragged category at that position. Only siblings are valid targets, and reordering is off while a search is active. Up and down arrow buttons were built first and removed.

- **Why native drag and drop:** nothing to install, and it shows how the events work.
- **Trade-off:** it doesn't work on touch screens, and keyboard-only users have no way to reorder. Revisit with `@dnd-kit` (or Alt+Up and Alt+Down on the handle) when mobile or accessibility work starts.

## D29. The transaction list is filtered and paged by the server
**Decided 2026-12-11.** `GET /transactions` takes `from`, `to`, `category_id`, `uncategorised`, `direction`, `q`, `limit` and `offset`, and returns `{ items, total }`, newest first (date, then id, so pages never overlap or skip). Filters combine with AND. Filtering by a category includes its subcategories; an archived category can still be filtered, since old transactions sit in it. Search is a case-insensitive "contains" on the description with `%`, `_` and `\` escaped so they mean themselves. The screen keeps the filters in the URL and shows more with a **Load more** button.

- **Why server-side:** the list will grow, and counting and filtering belong next to the data. One shared set of conditions builds both the page and the total, so they can't disagree.
- **Why Load more rather than page numbers:** it keeps the day groups intact when more rows arrive and suits a phone.
- **Trade-offs:** `total` costs a second query per request. Filters reset when you leave the page (they live in the URL, not in storage). After an add, edit or delete, the page reloads what is already on screen, up to the API's page limit of 200.

## D30. Money entry: pick a direction, type a positive amount
**Decided 2026-12-10.** The add and edit dialog has a Money out / Money in toggle and a positive amount field; the sign is applied in code (D15). `parseRand` is the only place text becomes cents and uses integer arithmetic only. It accepts "125.50", "125,5", "1 250" and "R1250", and rejects zero, negatives, more than two decimals and anything above R1 000 000 000, the API's limit. The API accepts any signed non-zero integer within that limit, and **does not check the sign against the category**, so a refund can be positive in an expense category.

- **Why:** typing a "-" is the easiest way to get D15's silent sign mistake. The toggle makes the direction a deliberate choice.
- **Trade-off:** two controls instead of one, and no negative amounts typed by hand. The API stays permissive so imports and refunds remain possible later.

## D31. Deleting a category that has transactions needs an explicit choice
**Decided 2026-12-12.** `DELETE /categories/{id}` still requires an archived category with no subcategories. If it has transactions, the request must say `?transactions=keep` (they become uncategorised) or `?transactions=delete`; without a choice the API returns 409 and changes nothing. The category and its transactions change in one database transaction, and the bulk update or delete is filtered by owner as well as category. `GET /categories/{id}/impact` returns the count so the dialog can show it before anything happens. The dialog preselects **Keep**, and **Delete them too** requires typing `DELETE`.

- **Closes the open question from Phase 2:** a kept transaction has no category, so it is classified by its sign like any other. Debt and Investment categories get no special treatment. If the Payment Planner needs to remember the original section, add it then.
- **Trade-off:** "keep" loses the link to the old category for good. Restoring an archived category beforehand is the way to avoid that, which is why only archived categories can be deleted.

### D32. A plan stores its rule, not its dates (D19 in practice)
Only paid and skipped payments are rows. Upcoming, overdue and calendar items are computed from the rule and "today" (Africa/Johannesburg, fixed UTC+2). Trade-off: every view recomputes; in return there is nothing to keep in sync when a plan is edited.

### D33. Bills and loans share one table; loan terms live beside it
`payment_plans` holds both (`plan_type` bill or debt). Loan-only data is in `debt_terms` (one row per plan) and `debt_rate_changes`. Trade-off: one join for loans, but bills stay simple and the calendar, pay and skip code is shared.

### D34. A Timeline hides the difference between bills and loans
The service builds a `Timeline` (end date, amount per due date, schedule rows). Bills are flat; loans take both from the amortisation schedule. Upcoming, calendar, pay defaults, due-date checks and stats all read the Timeline.

### D35. Loan maths is a pure module
`services/amortisation.py` has no database and no clock. Monthly compounding, `Decimal`, round half up per period, rates in basis points. Test vectors: R1,000,000 at 11.75% over 240 months = R10,837.07; R100,000 at 12% over 12 months = R8,884.88. Rounding is absorbed by a payment only within a small tolerance (R0.10 per month of term), so a skipped month can never be hidden by the last payment. A schedule stops if the balance passes 100x the principal (the loan is never repaid).

### D36. Loan terms lock once a payment or skip exists
Principal, rate and term can only be edited before any payment or skip (409 afterwards). The repayment mode can always change. A rate change must be dated after the first payment. Trade-off: less flexible, but the history can never disagree with the schedule.

### D37. A category in use by a plan cannot be deleted
`ON DELETE RESTRICT` plus a friendly 409. Deleting a plan keeps the transactions it created.

### D38. What-if projections are read-only
`GET /payment-plans/{id}/projections/extra-payment` rebuilds the schedule with extra payments added and returns the outcome next to the real schedule. It saves nothing. A one-off lump sum gives two outcomes (finish sooner, or a lower instalment with the same end date); a monthly extra gives one. Extras only land on still-scheduled dates.

### D39. The rate what-if replaces a real change on the same day
`GET /payment-plans/{id}/projections/rate` rebuilds the schedule with one hypothetical rate change. If a real change already starts that day it is swapped out for the what-if only. The instalment shown is the first one on or after the change date (not the next one due, which may come before it).

### D40. The price what-if is for bills only, over 12 months
`GET /payment-plans/{id}/projections/price` counts the due dates in the 12 months from a chosen date (default today) that are not already paid or skipped, at the current and the new price. A loan's cost comes from its schedule, so loans return 409.

### D41. An investment contribution is a bill-like plan in the Investments section
`plan_type="investment"`, created through the normal plan endpoint (loans keep their own). Its category must be an active Investments category. Paying it records a negative transaction (money out, D15). No new tables. Growth projections stay out of scope.

### D42. Budgets are monthly, with no rollover
`budgets.period` exists (only `monthly` for now) so weekly or yearly can be added later. Unused budget does not carry into the next month. Rollover can be layered on later without changing stored data.

### D43. Spent is computed, never stored
Spent for a category and month is the sum of that month's transactions for the category and its subcategories (the same lookup the transaction filters use), computed in SQL. It is net: a refund reduces it. Month boundaries are in Africa/Johannesburg time. Trade-off: every read aggregates; in return nothing can drift out of step with the transactions.

### D44. One standing limit per category; parent and child limits are independent
A partial unique index allows one live budget per user and category. A parent's spent includes its children, and child limits are not forced to add up to the parent's. Only Expenses, Debt and Investments categories can have a budget (planned payments land in the last two). Income gets no budget for now.

### D45. Planned is separate from spent
Planned is the sum of unpaid, unskipped due dates in the month for plans in the budget's category, read from the existing Timeline (D34). Remaining = limit - spent - planned. In a past month, planned items are overdue and the screen says so. Paid plans already count in spent because paying creates a transaction (D15).

### D46. Savings contributions are not transactions
`savings_contributions` is its own table. Moving your own money into savings is not spending, so it never touches budgets or expense totals. A negative contribution is a withdrawal. Trade-off: two places record money movement; a link to transactions can be added in Phase 6 if wanted.

### D47. The dashboard stays in Phase 6
It is better built once analytics exist. A small version can be pulled into 5.3 if wanted.