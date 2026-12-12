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