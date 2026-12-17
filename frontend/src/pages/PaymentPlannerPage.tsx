// frontend/src/pages/PaymentPlannerPage.tsx
import { useEffect, useMemo, useState } from "react";

import {
  createDebtPlan,
  createPlan,
  deletePlan,
  listCategories,
  listPlans,
  listUpcoming,
  payDueDate,
  skipDueDate,
  undoSkip,
  updateDebt,
  updatePlan,
  type Category,
  type DebtInput,
  type PaymentPlan,
  type PlanInput,
  type UpcomingItem,
} from "../api";
import DebtDialog from "../components/DebtDialog";
import DebtRow from "../components/DebtRow";
import ExtraPaymentDialog from "../components/ExtraPaymentDialog";
import PriceDialog from "../components/PriceDialog";
import DueRow from "../components/DueRow";
import PayDialog, { type PayTarget } from "../components/PayDialog";
import PlanDialog from "../components/PlanDialog";
import PlanRow from "../components/PlanRow";
import PlannerCalendar from "../components/PlannerCalendar";
import RateDialog from "../components/RateDialog";
import { errorMessage } from "../errors";
import { useLocalStorageState } from "../hooks/useLocalStorageState";
import { formatDate } from "../planDates";
import { toDateInput } from "../transactionGroups";
import "./PaymentPlannerPage.css";

const WINDOW_DAYS = 30;

type Failure = { key: string; message: string };
type Notice = { text: string; undo?: () => Promise<void> };
type SkipTarget = Pick<UpcomingItem, "plan_id" | "plan_name" | "due_date">;
type PageView = "calendar" | "list";

export default function PaymentPlannerPage() {
  const [plans, setPlans] = useState<PaymentPlan[]>([]);
  const [upcoming, setUpcoming] = useState<UpcomingItem[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [attempt, setAttempt] = useState(0);
  // Loading and error are derived by comparing against this key, so no effect
  // has to set "loading" before it starts.
  const requestKey = String(attempt);
  const [loadedKey, setLoadedKey] = useState("");
  const [failure, setFailure] = useState<Failure | null>(null);

  const [planDialog, setPlanDialog] = useState<{
    plan?: PaymentPlan;
    kind?: NonNullable<PlanInput["plan_type"]>;
  } | null>(null);
  const [debtDialog, setDebtDialog] = useState<{ plan?: PaymentPlan } | null>(null);
  // Held as an id, so the dialog always shows the loan as it is after a change.
  const [ratePlanId, setRatePlanId] = useState<number | null>(null);
  const [extraPlanId, setExtraPlanId] = useState<number | null>(null);
  const [pricePlanId, setPricePlanId] = useState<number | null>(null);
  const [payItem, setPayItem] = useState<PayTarget | null>(null);
  const [storedView, setPageView] = useLocalStorageState<PageView>(
    "ledgewise.planner-view",
    "calendar",
  );
  const pageView: PageView = storedView === "list" ? "list" : "calendar";
  // Goes up after every change so the calendar reloads its own data.
  const [version, setVersion] = useState(0);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [actionError, setActionError] = useState("");
  const [busyKey, setBusyKey] = useState("");

  // Worked out once when the page opens (the lazy form keeps render pure).
  const [today] = useState(() => toDateInput(new Date()));

  useEffect(() => {
    let cancelled = false;

    Promise.all([listPlans(), listUpcoming(WINDOW_DAYS), listCategories()])
      .then(([planData, upcomingData, categoryData]) => {
        if (cancelled) return;
        setPlans(planData);
        setUpcoming(upcomingData);
        setCategories(categoryData);
        setLoadedKey(requestKey);
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setFailure({
          key: requestKey,
          message: errorMessage(
            requestError,
            "Could not reach the server. Check that the API is running.",
          ),
        });
      });

    return () => {
      cancelled = true;
    };
  }, [requestKey]);

  const categoriesById = useMemo(
    () => new Map(categories.map((category) => [category.id, category])),
    [categories],
  );
  const ratePlan = plans.find((plan) => plan.id === ratePlanId) ?? null;
  const extraPlan = plans.find((plan) => plan.id === extraPlanId) ?? null;
  const pricePlan = plans.find((plan) => plan.id === pricePlanId) ?? null;
  const overdueCount = upcoming.filter((item) => item.status === "overdue").length;

  // After any change, reload plans and the due list together so the stats and
  // the list can't disagree.
  async function refresh() {
    const [planData, upcomingData] = await Promise.all([listPlans(), listUpcoming(WINDOW_DAYS)]);
    setPlans(planData);
    setUpcoming(upcomingData);
    setVersion((count) => count + 1);
  }

  async function handleSavePlan(changes: Partial<PlanInput>) {
    if (planDialog?.plan) {
      await updatePlan(planDialog.plan.id, changes);
      setNotice({
        text: planDialog.plan.plan_type === "investment" ? "Investment updated." : "Bill updated.",
      });
    } else {
      // Adding sends every field, so the changes object is complete here.
      await createPlan(changes as PlanInput);
      setNotice({ text: changes.plan_type === "investment" ? "Investment added." : "Bill added." });
    }
    await refresh();
  }

  async function handleSaveDebt(changes: Partial<DebtInput>) {
    const existing = debtDialog?.plan;
    if (existing) {
      // The loan terms and the plan's name and category live in different places.
      const { name, category_id, ...loan } = changes;
      if (Object.keys(loan).length > 0) await updateDebt(existing.id, loan);
      if (name !== undefined || category_id !== undefined) {
        await updatePlan(existing.id, { name, category_id });
      }
      setNotice({ text: "Loan updated." });
    } else {
      // Adding sends every field, so the changes object is complete here.
      await createDebtPlan(changes as DebtInput);
      setNotice({ text: "Loan added." });
    }
    await refresh();
  }

  function handleEdit(plan: PaymentPlan) {
    if (plan.plan_type === "debt") setDebtDialog({ plan });
    else setPlanDialog({ plan });
  }

  async function handleDeletePlan(plan: PaymentPlan) {
    await deletePlan(plan.id);
    setNotice({ text: `${plan.name} deleted. Payments already made stay in Transactions.` });
    await refresh();
  }

  async function handlePay(input: { amount_cents: number; paid_on: string }) {
    if (!payItem) return;
    await payDueDate(payItem.plan_id, { due_date: payItem.due_date, ...input });
    setNotice({ text: `${payItem.plan_name} marked as paid.` });
    await refresh();
  }

  async function handleSkip(item: SkipTarget) {
    const key = `${item.plan_id}:${item.due_date}`;
    setBusyKey(key);
    setActionError("");
    try {
      await skipDueDate(item.plan_id, item.due_date);
      setNotice({
        text: `Skipped ${item.plan_name} for ${formatDate(item.due_date)}.`,
        undo: async () => {
          await undoSkip(item.plan_id, item.due_date);
          setNotice({ text: `Brought back ${item.plan_name} for ${formatDate(item.due_date)}.` });
          await refresh();
        },
      });
      await refresh();
    } catch (requestError) {
      setActionError(errorMessage(requestError, "Could not skip that payment. Please try again."));
    } finally {
      setBusyKey("");
    }
  }

  async function handleUndo(current: Notice) {
    if (!current.undo) return;
    setActionError("");
    try {
      await current.undo();
    } catch (requestError) {
      setActionError(errorMessage(requestError, "Could not undo that. Please try again."));
    }
  }

  const errorText = failure?.key === requestKey ? failure.message : "";
  const loading = errorText === "" && loadedKey !== requestKey;
  const ready = errorText === "" && !loading;

  return (
    <>
      <header className="planner-header">
        <div>
          <h1 className="planner-title">Payment planner</h1>
          <p className="planner-description">
            Bills, loans and investments that repeat, what is due next, and what you have paid.
          </p>
        </div>
        <div className="planner-header-actions">
          <button className="tx-button" type="button" onClick={() => setPlanDialog({})}>
            + Add bill
          </button>
          <button
            className="tx-button tx-button-quiet"
            type="button"
            onClick={() => setDebtDialog({})}
          >
            + Add loan
          </button>
          <button
            className="tx-button tx-button-quiet"
            type="button"
            onClick={() => setPlanDialog({ kind: "investment" })}
          >
            + Add investment
          </button>
        </div>
      </header>

      <div className="planner-tabs" role="group" aria-label="Show as">
        {(["calendar", "list"] as const).map((name) => (
          <button
            key={name}
            className="cal-view-button"
            type="button"
            aria-pressed={pageView === name}
            onClick={() => setPageView(name)}
          >
            {name === "calendar" ? "Calendar" : "List"}
          </button>
        ))}
      </div>

      {notice && (
        <div className="planner-notice" role="status">
          <span className="planner-notice-text">{notice.text}</span>
          {notice.undo && (
            <button className="tx-action" type="button" onClick={() => void handleUndo(notice)}>
              Undo
            </button>
          )}
          <button className="tx-action" type="button" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      {actionError && (
        <p className="tx-error" role="alert">
          {actionError}
        </p>
      )}

      {loading && <p className="planner-message">Loading your bills…</p>}

      {errorText !== "" && (
        <div className="planner-message" role="alert">
          <p>{errorText}</p>
          <button
            className="tx-button"
            type="button"
            onClick={() => setAttempt((count) => count + 1)}
          >
            Try again
          </button>
        </div>
      )}

      {ready && plans.length === 0 && (
        <div className="planner-empty">
          <p className="planner-empty-title">Nothing planned yet</p>
          <p className="planner-empty-text">
            Add rent, insurance or anything else that repeats, or a loan you are paying off, and it
            will show up here when it is due.
          </p>
          <div className="planner-header-actions">
            <button className="tx-button" type="button" onClick={() => setPlanDialog({})}>
              + Add bill
            </button>
            <button
              className="tx-button tx-button-quiet"
              type="button"
              onClick={() => setDebtDialog({})}
            >
              + Add loan
            </button>
            <button
              className="tx-button tx-button-quiet"
              type="button"
              onClick={() => setPlanDialog({ kind: "investment" })}
            >
              + Add investment
            </button>
          </div>
        </div>
      )}

      {ready && plans.length > 0 && pageView === "calendar" && (
        <>
          {overdueCount > 0 && (
            <p className="planner-overdue" role="status">
              <span className="planner-badge">{overdueCount} overdue</span>
              <button className="tx-action" type="button" onClick={() => setPageView("list")}>
                Show in the list
              </button>
            </p>
          )}
          <PlannerCalendar
            today={today}
            version={version}
            busyKey={busyKey}
            onPay={setPayItem}
            onSkip={(item) => void handleSkip(item)}
          />
        </>
      )}

      {ready && plans.length > 0 && pageView === "list" && (
        <section className="planner-section" aria-labelledby="due-heading">
          <h2 className="planner-section-heading" id="due-heading">
            Due now and next {WINDOW_DAYS} days
            {overdueCount > 0 && <span className="planner-badge">{overdueCount} overdue</span>}
          </h2>
          {upcoming.length === 0 ? (
            <div className="planner-empty">
              <p className="planner-empty-title">You are all caught up</p>
              <p className="planner-empty-text">Nothing is due in the next {WINDOW_DAYS} days.</p>
            </div>
          ) : (
            <div className="pp-list">
              {upcoming.map((item) => (
                <DueRow
                  key={`${item.plan_id}:${item.due_date}`}
                  item={item}
                  today={today}
                  busy={busyKey === `${item.plan_id}:${item.due_date}`}
                  onPay={setPayItem}
                  onSkip={(due) => void handleSkip(due)}
                />
              ))}
            </div>
          )}
        </section>
      )}

      {ready && plans.length > 0 && (
        <section className="planner-section" aria-labelledby="bills-heading">
          <h2 className="planner-section-heading" id="bills-heading">
            Your bills, loans and investments
          </h2>
          <div className="pp-list">
            {plans.map((plan) =>
              plan.debt ? (
                <DebtRow
                  key={plan.id}
                  plan={plan}
                  category={categoriesById.get(plan.category_id)}
                  version={version}
                  onEdit={handleEdit}
                  onRate={(item) => setRatePlanId(item.id)}
                  onExtra={(item) => setExtraPlanId(item.id)}
                  onDelete={handleDeletePlan}
                />
              ) : (
                <PlanRow
                  key={plan.id}
                  plan={plan}
                  category={categoriesById.get(plan.category_id)}
                  onEdit={handleEdit}
                  onPrice={(item) => setPricePlanId(item.id)}
                  onDelete={handleDeletePlan}
                />
              ),
            )}
          </div>
        </section>
      )}

      {planDialog && (
        <PlanDialog
          key={planDialog.plan?.id ?? `new-${planDialog.kind ?? "bill"}`}
          plan={planDialog.plan}
          kind={
            planDialog.plan
              ? planDialog.plan.plan_type === "investment"
                ? "investment"
                : "bill"
              : (planDialog.kind ?? "bill")
          }
          categories={categories}
          onClose={() => setPlanDialog(null)}
          onSave={handleSavePlan}
        />
      )}

      {debtDialog && (
        <DebtDialog
          key={debtDialog.plan?.id ?? "new"}
          plan={debtDialog.plan}
          categories={categories}
          onClose={() => setDebtDialog(null)}
          onSave={handleSaveDebt}
        />
      )}

      {ratePlan && (
        <RateDialog
          key={ratePlan.id}
          plan={ratePlan}
          onClose={() => setRatePlanId(null)}
          onChanged={refresh}
        />
      )}

      {extraPlan && (
        <ExtraPaymentDialog
          key={extraPlan.id}
          plan={extraPlan}
          onClose={() => setExtraPlanId(null)}
        />
      )}

      {pricePlan && (
        <PriceDialog key={pricePlan.id} plan={pricePlan} onClose={() => setPricePlanId(null)} />
      )}

      {payItem && (
        <PayDialog
          key={`${payItem.plan_id}:${payItem.due_date}`}
          item={payItem}
          onClose={() => setPayItem(null)}
          onPay={handlePay}
        />
      )}
    </>
  );
}