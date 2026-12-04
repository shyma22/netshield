import React from "react";

const LABEL = { pass: "passed", warn: "flagged", stop: "STOPPED", skip: "not reached" };

// Shows each pipeline stage in order. Stages appear one after another.
export default function Trace({ trace }) {
  if (!trace) return null;
  return (
    <div className="trace">
      {trace.map((t, i) => (
        <React.Fragment key={t.stage}>
          {i > 0 && <span className="arrow">→</span>}
          <div className={`stage ${t.state}`} style={{ animationDelay: `${i * 0.25}s` }}>
            <b>{t.stage}</b>
            <small>{LABEL[t.state]}</small>
          </div>
        </React.Fragment>
      ))}
    </div>
  );
}
