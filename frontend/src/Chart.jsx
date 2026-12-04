import React from "react";

const COLORS = { allowed: "#4ade80", flagged: "#fbbf24", redacted: "#fb923c", blocked: "#f87171" };

// Bars: totals by status. Strip: the latest events, oldest to newest, so new ones appear on the right.
export default function Chart({ stats, events }) {
  const entries = Object.entries(stats.by_status).filter(([k]) => COLORS[k]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  const recent = events.filter((e) => COLORS[e.status]).slice(0, 40).reverse();
  return (
    <div className="card">
      <b>Live activity</b>
      <div className="bars">
        {entries.map(([k, v]) => (
          <div key={k} className="bar">
            <span>{k}</span>
            <div className="track"><div style={{ width: `${(v / max) * 100}%`, background: COLORS[k] }} /></div>
            <span>{v}</span>
          </div>
        ))}
      </div>
      <div className="strip" title="Latest events, newest on the right">
        {recent.map((e) => (
          <i key={e.id} style={{ background: COLORS[e.status] }} title={`#${e.id} ${e.status}`} />
        ))}
      </div>
    </div>
  );
}
