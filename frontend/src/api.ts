// frontend/src/api.ts
const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const TOKEN_KEY = "ledgewise_token";

export type User = {
  id: number;
  email: string;
  is_active: boolean;
  created_at: string;
};

export type Classification = "income" | "expense" | "debt" | "investment";

export type Category = {
  id: number;
  name: string;
  classification: Classification;
  parent_id: number | null;
  icon: string;
  colour: string;
  description: string | null;
  is_archived: boolean;
  is_default: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_URL}${path}`, { ...init, headers });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const message =
      typeof body?.detail === "string"
        ? body.detail
        : "Please check your input and try again";
    throw new ApiError(response.status, message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

// ---- Auth ----

export function register(email: string, password: string): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export async function login(email: string, password: string): Promise<void> {
  // The login endpoint expects form data with a field called "username".
  const body = new URLSearchParams({ username: email, password });
  const data = await request<{ access_token: string }>("/auth/login", {
    method: "POST",
    body,
  });
  setToken(data.access_token);
}

export function getMe(): Promise<User> {
  return request<User>("/auth/me");
}

// ---- Categories ----

export function listCategories(): Promise<Category[]> {
  return request<Category[]>("/categories");
}

export function createCategory(input: {
  name: string;
  classification?: Classification;
  parent_id?: number;
}): Promise<Category> {
  return request<Category>("/categories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function renameCategory(id: number, name: string): Promise<Category> {
  return request<Category>(`/categories/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export function archiveCategory(id: number): Promise<Category> {
  return request<Category>(`/categories/${id}/archive`, { method: "POST" });
}

export function restoreCategory(id: number): Promise<Category> {
  return request<Category>(`/categories/${id}/restore`, { method: "POST" });
}

export type TransactionChoice = "keep" | "delete";

export function getCategoryImpact(id: number): Promise<{ transaction_count: number }> {
  return request<{ transaction_count: number }>(`/categories/${id}/impact`);
}

// A category that has transactions needs a choice: keep them (uncategorised) or
// delete them with it. Without one, the API refuses with a 409.
export function deleteCategory(id: number, transactions?: TransactionChoice): Promise<void> {
  const query = transactions ? `?transactions=${transactions}` : "";
  return request<void>(`/categories/${id}${query}`, { method: "DELETE" });
}

export type CategoryChanges = {
  name?: string;
  icon?: string;
  colour?: string;
  description?: string | null;
  parent_id?: number | null;
};

export function updateCategory(id: number, changes: CategoryChanges): Promise<Category> {
  return request<Category>(`/categories/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });
}

export function reorderCategories(ids: number[]): Promise<Category[]> {
  return request<Category[]>("/categories/order", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
}

export type Transaction = {
  id: number;
  amount_cents: number;
  occurred_on: string; // "YYYY-MM-DD"
  description: string;
  category_id: number | null;
  created_at: string;
  updated_at: string;
};

export type TransactionInput = {
  amount_cents: number;
  occurred_on: string;
  description: string;
  category_id: number | null;
};

export type TransactionPage = { items: Transaction[]; total: number };

// What the list can be narrowed to. `category` is a category id as text, or
// "none" for uncategorised; `from` and `to` are "YYYY-MM-DD".
export type TransactionFilters = {
  q?: string;
  from?: string;
  to?: string;
  category?: string;
  direction?: "in" | "out";
};

export function listTransactions(
  filters: TransactionFilters = {},
  offset = 0,
  limit = 50,
): Promise<TransactionPage> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (filters.q) params.set("q", filters.q);
  if (filters.from) params.set("from", filters.from);
  if (filters.to) params.set("to", filters.to);
  if (filters.direction) params.set("direction", filters.direction);
  if (filters.category === "none") params.set("uncategorised", "true");
  else if (filters.category) params.set("category_id", filters.category);
  return request<TransactionPage>(`/transactions?${params.toString()}`);
}

export function createTransaction(input: TransactionInput): Promise<Transaction> {
  return request<Transaction>("/transactions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function updateTransaction(
  id: number,
  changes: Partial<TransactionInput>,
): Promise<Transaction> {
  return request<Transaction>(`/transactions/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });
}

export function deleteTransaction(id: number): Promise<void> {
  return request<void>(`/transactions/${id}`, { method: "DELETE" });
}

// ---- Payment planner (bills) ----------------------------------------------

export type Frequency = "weekly" | "fortnightly" | "monthly" | "quarterly" | "yearly";

export type PlanStats = {
  payments_completed: number;
  total_paid_cents: number;
  next_due_date: string | null; // "YYYY-MM-DD"; can be an overdue date
  remaining_payments: number | null; // only when the plan has an end date
  paid_this_month: number;
  paid_this_year: number;
};

export type PaymentPlan = {
  id: number;
  plan_type: string;
  name: string;
  category_id: number;
  amount_cents: number; // always positive; paying records it as money out
  frequency: Frequency;
  start_date: string;
  end_date: string | null;
  stats: PlanStats;
  debt: DebtSummary | null; // present for loans, null for bills
};

export type PlanInput = {
  plan_type?: "bill" | "investment"; // only sent when adding; defaults to a bill
  name: string;
  category_id: number;
  amount_cents: number;
  frequency: Frequency;
  start_date: string;
  end_date: string | null; // null means ongoing
};

export type UpcomingItem = {
  plan_id: number;
  plan_name: string;
  category_id: number;
  due_date: string;
  amount_cents: number;
  status: "overdue" | "upcoming";
};

export type PlanPayment = {
  id: number;
  plan_id: number;
  due_date: string;
  status: "paid" | "skipped";
  amount_cents: number | null;
  paid_on: string | null;
  transaction_id: number | null;
  created_at: string;
};

const JSON_HEADERS = { "Content-Type": "application/json" };

export function listPlans(): Promise<PaymentPlan[]> {
  return request<PaymentPlan[]>("/payment-plans");
}

export function createPlan(input: PlanInput): Promise<PaymentPlan> {
  return request<PaymentPlan>("/payment-plans", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(input),
  });
}

export function updatePlan(id: number, changes: Partial<PlanInput>): Promise<PaymentPlan> {
  return request<PaymentPlan>(`/payment-plans/${id}`, {
    method: "PATCH",
    headers: JSON_HEADERS,
    body: JSON.stringify(changes),
  });
}

export function deletePlan(id: number): Promise<void> {
  return request<void>(`/payment-plans/${id}`, { method: "DELETE" });
}

// Overdue dates plus everything due in the next `days` days, soonest first.
export function listUpcoming(days = 30): Promise<UpcomingItem[]> {
  return request<UpcomingItem[]>(`/payment-plans/upcoming?days=${days}`);
}

export function listPlanPayments(planId: number): Promise<PlanPayment[]> {
  return request<PlanPayment[]>(`/payment-plans/${planId}/payments`);
}

// Marks one due date paid and creates the matching transaction. Leave the
// amount and date out to use the plan's amount and today.
export function payDueDate(
  planId: number,
  input: { due_date: string; amount_cents?: number; paid_on?: string },
): Promise<PlanPayment> {
  return request<PlanPayment>(`/payment-plans/${planId}/payments`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(input),
  });
}

export function skipDueDate(planId: number, dueDate: string): Promise<PlanPayment> {
  return request<PlanPayment>(`/payment-plans/${planId}/skips`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ due_date: dueDate }),
  });
}

export function undoSkip(planId: number, dueDate: string): Promise<void> {
  return request<void>(`/payment-plans/${planId}/skips/${dueDate}`, { method: "DELETE" });
}

// ---- Payment planner calendar ----------------------------------------------

export type CalendarStatus = "paid" | "skipped" | "overdue" | "upcoming";

export type CalendarItem = {
  plan_id: number;
  plan_name: string;
  category_id: number;
  due_date: string; // "YYYY-MM-DD"
  amount_cents: number; // what was paid, for a paid item; otherwise the plan's amount
  status: CalendarStatus;
  paid_on: string | null;
};

// Every due date from `from` to `to` (both included, at most 400 days apart),
// paid and skipped ones too.
export function listCalendar(from: string, to: string): Promise<CalendarItem[]> {
  return request<CalendarItem[]>(`/payment-plans/calendar?from=${from}&to=${to}`);
}
// ---- Debt plans (loans) ----------------------------------------------------

export type InstalmentMode = "keep_end_date" | "keep_instalment";

export type DebtSummary = {
  principal_cents: number;
  rate_bp: number; // the rate in force today, in basis points: 1175 is 11.75%
  starting_rate_bp: number; // the rate the loan began with
  term_months: number;
  instalment_mode: InstalmentMode;
  balance_cents: number;
  principal_repaid_cents: number;
  interest_so_far_cents: number;
  interest_to_come_cents: number;
  instalment_cents: number; // the next scheduled payment; 0 once repaid
  payments_remaining: number;
  payoff_date: string | null;
  never_paid_off: boolean; // the payments don't cover the interest
};

export type DebtInput = {
  name: string;
  category_id: number;
  principal_cents: number;
  rate_bp: number;
  term_months: number;
  first_payment_date: string;
  instalment_mode: InstalmentMode;
};

export type ScheduleRow = {
  number: number;
  due_date: string;
  rate_bp: number;
  opening_cents: number;
  interest_cents: number;
  scheduled_cents: number;
  payment_cents: number;
  principal_cents: number;
  closing_cents: number;
  status: "paid" | "skipped" | "overdue" | "scheduled";
};

export type Amortisation = { summary: DebtSummary; rows: ScheduleRow[] };

export type RateChange = {
  id: number;
  plan_id: number;
  effective_date: string;
  rate_bp: number;
};

export type DebtPreview = {
  instalment_cents: number;
  total_interest_cents: number;
  total_paid_cents: number;
};

export function createDebtPlan(input: DebtInput): Promise<PaymentPlan> {
  return request<PaymentPlan>("/payment-plans/debts", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(input),
  });
}

// Loan terms (amount, rate, term, first payment) only change before any payment
// is recorded. The repayment mode can change at any time.
export function updateDebt(
  id: number,
  changes: Partial<Omit<DebtInput, "name" | "category_id">>,
): Promise<PaymentPlan> {
  return request<PaymentPlan>(`/payment-plans/${id}/debt`, {
    method: "PATCH",
    headers: JSON_HEADERS,
    body: JSON.stringify(changes),
  });
}

export function getAmortisation(id: number): Promise<Amortisation> {
  return request<Amortisation>(`/payment-plans/${id}/amortisation`);
}

export function listRateChanges(id: number): Promise<RateChange[]> {
  return request<RateChange[]>(`/payment-plans/${id}/rate-changes`);
}

export function addRateChange(
  id: number,
  input: { effective_date: string; rate_bp: number },
): Promise<RateChange> {
  return request<RateChange>(`/payment-plans/${id}/rate-changes`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(input),
  });
}

export function deleteRateChange(id: number, changeId: number): Promise<void> {
  return request<void>(`/payment-plans/${id}/rate-changes/${changeId}`, { method: "DELETE" });
}

// The instalment and total interest for a loan, worked out by the server with
// the same maths a saved plan uses. Nothing is saved.
export function previewDebt(
  principalCents: number,
  rateBp: number,
  termMonths: number,
): Promise<DebtPreview> {
  return request<DebtPreview>(
    `/payment-plans/debt-preview?principal_cents=${principalCents}&rate_bp=${rateBp}&term_months=${termMonths}`,
  );
}

export type ExtraPaymentOutcome = {
  key: "finish_sooner" | "lower_instalment";
  title: string;
  payoff_date: string | null;
  payments_remaining: number;
  instalment_cents: number;
  interest_to_come_cents: number;
  interest_saved_cents: number;
  months_saved: number;
  extra_paid_cents: number;
};

export type ExtraPaymentProjection = {
  kind: "once" | "monthly";
  extra_cents: number;
  from_date: string;
  baseline: ExtraPaymentOutcome;
  outcomes: ExtraPaymentOutcome[];
  assumptions: string[];
};

// A what-if for a loan: nothing is saved. Leave fromDate empty to start with the
// next payment.
export function projectExtraPayment(
  planId: number,
  extraCents: number,
  kind: "once" | "monthly",
  fromDate: string,
): Promise<ExtraPaymentProjection> {
  const params = new URLSearchParams({ extra_cents: String(extraCents), kind });
  if (fromDate) params.set("from_date", fromDate);
  return request<ExtraPaymentProjection>(
    `/payment-plans/${planId}/projections/extra-payment?${params.toString()}`,
  );
}

// frontend/src/api.ts  (APPEND everything below to the BOTTOM of api.ts. Keep the rest.)

export type RateOutcome = {
  payoff_date: string | null;
  payments_remaining: number;
  instalment_cents: number;
  interest_to_come_cents: number;
};

export type RateProjection = {
  rate_bp: number;
  from_date: string;
  instalment_mode: "keep_end_date" | "keep_instalment";
  baseline: RateOutcome;
  scenario: RateOutcome;
  instalment_change_cents: number;
  interest_change_cents: number;
  months_change: number;
  assumptions: string[];
};

// A what-if for a different interest rate: nothing is saved.
export function projectRate(
  planId: number,
  rateBp: number,
  fromDate: string,
): Promise<RateProjection> {
  return request<RateProjection>(
    `/payment-plans/${planId}/projections/rate?rate_bp=${rateBp}&from_date=${fromDate}`,
  );
}

// frontend/src/api.ts  (APPEND everything below to the BOTTOM of api.ts. Keep the rest.)

export type PriceProjection = {
  from_date: string;
  to_date: string;
  payments_in_window: number;
  current_amount_cents: number;
  new_amount_cents: number;
  current_total_cents: number;
  new_total_cents: number;
  extra_cost_cents: number; // negative means a saving
  assumptions: string[];
};

// A what-if for a bill's price over the next 12 months: nothing is saved.
// Leave fromDate empty to start today.
export function projectPrice(
  planId: number,
  newAmountCents: number,
  fromDate: string,
): Promise<PriceProjection> {
  const params = new URLSearchParams({ new_amount_cents: String(newAmountCents) });
  if (fromDate) params.set("from_date", fromDate);
  return request<PriceProjection>(
    `/payment-plans/${planId}/projections/price?${params.toString()}`,
  );
}