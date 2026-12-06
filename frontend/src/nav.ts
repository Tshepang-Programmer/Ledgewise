import type { IconName } from "./components/Icon";

export type NavItem = {
  path: string;
  label: string;
  icon: IconName;
  description: string;
};

export const NAV_ITEMS: NavItem[] = [
  { path: "/dashboard", label: "Dashboard", icon: "dashboard", description: "A short overview of your income, spending and balance." },
  { path: "/transactions", label: "Transactions", icon: "transactions", description: "Your income and expenses in one list." },
  { path: "/payment-planner", label: "Payment Planner", icon: "planner", description: "Scheduled bills, debt repayments and investment contributions." },
  { path: "/categories", label: "Categories", icon: "categories", description: "Organise your money into Income, Expenses, Debt and Investments." },
  { path: "/budgets", label: "Budgets", icon: "budgets", description: "Set monthly limits and see how you are tracking." },
  { path: "/savings-goals", label: "Savings Goals", icon: "goals", description: "Save towards what matters, one goal at a time." },
  { path: "/analytics", label: "Analytics", icon: "analytics", description: "Explore your spending and income in more depth." },
];

export const SETTINGS_ITEM: NavItem = {
  path: "/settings",
  label: "Settings",
  icon: "settings",
  description: "Account details, security and appearance.",
};