// frontend/src/loanModes.ts
import type { InstalmentMode } from "./api";

// What each repayment mode means, in the words the screens use. Kept apart from
// the dialogs because a file that exports components can only export components.
export const MODE_TEXT: Record<InstalmentMode, { title: string; detail: string }> = {
  keep_end_date: {
    title: "Keep the end date",
    detail:
      "If the interest rate changes, your instalment changes with it, so the loan still finishes on the same date.",
  },
  keep_instalment: {
    title: "Keep the instalment",
    detail:
      "If the interest rate changes, your instalment stays the same and the loan finishes sooner or later.",
  },
};