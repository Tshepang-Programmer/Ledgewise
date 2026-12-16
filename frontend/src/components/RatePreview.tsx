// frontend/src/components/RatePreview.tsx
import { useEffect, useState } from "react";

import { projectRate, type RateProjection } from "../api";
import { errorMessage } from "../errors";
import { formatRand } from "../money";
import { formatDate } from "../planDates";
import "./ExtraPayment.css";
import "./Planner.css";

type RatePreviewProps = {
  planId: number;
  rateBp: number | null; // null while the typed rate isn't valid yet
  fromDate: string;
};

type Loaded = { key: string; projection: RateProjection };
type Failure = { key: string; message: string };

const DEBOUNCE_MS = 400;

// "+R120.00", "-R85.50" or "no change"; green when it costs less, red when more.
function Change({ cents }: { cents: number }) {
  if (cents === 0) return <span>no change</span>;
  const className = cents < 0 ? "ep-less" : "ep-more";
  return (
    <span className={className}>
      {cents < 0 ? "−" : "+"}
      {formatRand(cents)}
    </span>
  );
}

export default function RatePreview({ planId, rateBp, fromDate }: RatePreviewProps) {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);

  const key = rateBp === null || !fromDate ? "" : `${rateBp}|${fromDate}`;

  useEffect(() => {
    if (rateBp === null || !fromDate) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      projectRate(planId, rateBp, fromDate)
        .then((projection) => {
          if (!cancelled) setLoaded({ key, projection });
        })
        .catch((requestError: unknown) => {
          if (!cancelled) {
            setFailure({ key, message: errorMessage(requestError, "Could not work that out.") });
          }
        });
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [planId, rateBp, fromDate, key]);

  if (key === "") return null;

  const projection = loaded !== null && loaded.key === key ? loaded.projection : null;
  const failed = failure !== null && failure.key === key ? failure.message : "";

  if (failed) return <p className="pp-hint">{failed}</p>;
  if (!projection) return <p className="pp-hint">Working out the effect…</p>;

  const { baseline, scenario } = projection;
  return (
    <div className="ep-preview" aria-live="polite">
      <h4 className="ep-preview-title">If you record this</h4>
      <dl className="ep-facts">
        <dt>Instalment</dt>
        <dd>
          {formatRand(baseline.instalment_cents)} → {formatRand(scenario.instalment_cents)}{" "}
          (<Change cents={projection.instalment_change_cents} />)
        </dd>
        <dt>Interest still to pay</dt>
        <dd>
          {formatRand(scenario.interest_to_come_cents)} (
          <Change cents={projection.interest_change_cents} />)
        </dd>
        <dt>Paid off</dt>
        <dd>
          {baseline.payoff_date ? formatDate(baseline.payoff_date) : "Never"} →{" "}
          {scenario.payoff_date ? formatDate(scenario.payoff_date) : "Never"}
        </dd>
      </dl>
      <details className="ep-assumptions">
        <summary>What this assumes</summary>
        <ul>
          {projection.assumptions.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}