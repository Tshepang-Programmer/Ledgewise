// frontend/src/components/PlannerCalendar.tsx
import { useEffect, useMemo, useState } from "react";

import { listCalendar, type CalendarItem } from "../api";
import {
  CALENDAR_VIEWS,
  groupByDate,
  rangeFor,
  shiftAnchor,
  STATUS_LABELS,
  titleFor,
  yearMonths,
  type CalendarView,
} from "../calendarDates";
import { errorMessage } from "../errors";
import { useLocalStorageState } from "../hooks/useLocalStorageState";
import CalendarDay from "./CalendarDay";
import CalendarMonth from "./CalendarMonth";
import CalendarWeek from "./CalendarWeek";
import CalendarYear from "./CalendarYear";
import "./Calendar.css";
import "./Transactions.css";

type PlannerCalendarProps = {
  today: string;
  // Goes up every time the page changes something, so the calendar reloads.
  version: number;
  busyKey: string;
  onPay: (item: CalendarItem) => void;
  onSkip: (item: CalendarItem) => void;
};

type Failure = { key: string; message: string };

const VIEW_LABELS: Record<CalendarView, string> = {
  day: "Day",
  week: "Week",
  month: "Month",
  year: "Year",
};

export default function PlannerCalendar({
  today,
  version,
  busyKey,
  onPay,
  onSkip,
}: PlannerCalendarProps) {
  const [storedView, setView] = useLocalStorageState<CalendarView>("ledgewise.calendar-view", "month");
  // Anything unexpected in storage falls back to the month view.
  const view = CALENDAR_VIEWS.includes(storedView) ? storedView : "month";
  const [anchor, setAnchor] = useState(today);

  const [items, setItems] = useState<CalendarItem[]>([]);
  const [attempt, setAttempt] = useState(0);
  const { from, to } = rangeFor(view, anchor);
  const requestKey = `${version}:${attempt}:${from}:${to}`;
  const [loadedKey, setLoadedKey] = useState("");
  const [failure, setFailure] = useState<Failure | null>(null);

  useEffect(() => {
    let cancelled = false;

    listCalendar(from, to)
      .then((data) => {
        if (cancelled) return;
        setItems(data);
        setLoadedKey(requestKey);
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setFailure({
          key: requestKey,
          message: errorMessage(requestError, "Could not load the calendar. Check the API is running."),
        });
      });

    return () => {
      cancelled = true;
    };
  }, [from, to, requestKey]);

  const byDate = useMemo(() => groupByDate(items), [items]);

  function openDay(date: string) {
    setAnchor(date);
    setView("day");
  }

  function openMonth(date: string) {
    setAnchor(date);
    setView("month");
  }

  const errorText = failure?.key === requestKey ? failure.message : "";
  const firstLoad = loadedKey === "" && errorText === "";
  // After the first load, the old view stays on screen (dimmed) while the next one loads.
  const refreshing = !firstLoad && loadedKey !== requestKey && errorText === "";

  return (
    <section className="cal" aria-label="Calendar">
      <div className="cal-toolbar">
        <div className="cal-nav">
          <button
            className="tx-button tx-button-quiet"
            type="button"
            aria-label="Previous"
            onClick={() => setAnchor(shiftAnchor(view, anchor, -1))}
          >
            ‹
          </button>
          <button
            className="tx-button tx-button-quiet"
            type="button"
            onClick={() => setAnchor(today)}
          >
            Today
          </button>
          <button
            className="tx-button tx-button-quiet"
            type="button"
            aria-label="Next"
            onClick={() => setAnchor(shiftAnchor(view, anchor, 1))}
          >
            ›
          </button>
        </div>

        <h3 className="cal-title" aria-live="polite">
          {titleFor(view, anchor)}
        </h3>

        <div className="cal-views" role="group" aria-label="Calendar view">
          {CALENDAR_VIEWS.map((name) => (
            <button
              key={name}
              className="cal-view-button"
              type="button"
              aria-pressed={view === name}
              onClick={() => setView(name)}
            >
              {VIEW_LABELS[name]}
            </button>
          ))}
        </div>
      </div>

      {firstLoad && <p className="planner-message">Loading the calendar…</p>}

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

      {!firstLoad && errorText === "" && (
        <div className="cal-body" data-refreshing={refreshing} aria-busy={refreshing}>
          {view === "month" && (
            <CalendarMonth anchor={anchor} today={today} byDate={byDate} onOpenDay={openDay} />
          )}
          {view === "week" && (
            <CalendarWeek anchor={anchor} today={today} byDate={byDate} onOpenDay={openDay} />
          )}
          {view === "year" && (
            <CalendarYear
              months={yearMonths(anchor)}
              today={today}
              byDate={byDate}
              onOpenDay={openDay}
              onOpenMonth={openMonth}
            />
          )}
          {view === "day" && (
            <CalendarDay
              items={byDate.get(anchor) ?? []}
              busyKey={busyKey}
              onPay={onPay}
              onSkip={onSkip}
            />
          )}
        </div>
      )}

      <ul className="cal-legend" aria-label="Colour key">
        {(["overdue", "upcoming", "paid", "skipped"] as const).map((status) => (
          <li key={status} className="cal-legend-item" data-status={status}>
            <span className="cal-legend-swatch" />
            {STATUS_LABELS[status]}
          </li>
        ))}
      </ul>
    </section>
  );
}
