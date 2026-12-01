import React, { useEffect, useState } from "react";
import { api } from "./api.js";

export default function Dashboard() {
  const [key, setKey] = useState("");
  const [data, setData] = useState(null);
  const [policy, setPolicy] = useState(null);
  const [error, setError] = useState("");

  async function refresh() {
    try {
      const [stats, events, chain] = await Promise.all(
        ["/admin/stats", "/admin/events", "/admin/verify"].map((p) => api(p, key)));
      setData({ stats, events, chain });
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }

  async function connect() {
    try {
      setPolicy(await api("/admin/policy", key));
      await refresh();
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    if (!data) return;
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [data !== null, key]);

  async function save() {
    try {
      await api("/admin/policy", key, { method: "PUT", headers: { "Content-Type": "application/json" },
                                        body: JSON.stringify(policy) });
      await refresh();
    } catch (e) {
      setError(e.message);
    }
  }

  const set = (name, value) => setPolicy({ ...policy, [name]: value });

  return (
    <>
      <div className="row">
        <input type="password" placeholder="Admin API key" value={key} onChange={(e) => setKey(e.target.value)} />
        <button onClick={connect}>Connect</button>
      </div>
      {error && <p className="blocked">{error}</p>}
      {data && (
        <>
          <div className="card">
            Events: {data.stats.total} | Average latency: {data.stats.avg_latency_ms} ms{"\n"}
            Status: {Object.entries(data.stats.by_status).map(([k, v]) => `${k} ${v}`).join(", ")}{"\n"}
            Attacks: {Object.entries(data.stats.by_attack).map(([k, v]) => `${k} ${v}`).join(", ") || "none"}{"\n"}
            <span className={data.chain.valid ? "allowed" : "blocked"}>
              {data.chain.valid ? `Audit chain intact (${data.chain.records} records)`
                : `TAMPERING DETECTED at record ${data.chain.broken_at_id}`}
            </span>
          </div>
          {policy && (
            <div className="card row">
              {["block_threshold", "flag_threshold"].map((n) => (
                <label key={n}>{n} <input type="number" min="0" max="1" step="0.05" value={policy[n]}
                  onChange={(e) => set(n, Number(e.target.value))} /></label>
              ))}
              {["pii_action", "secret_action"].map((n) => (
                <label key={n}>{n} <select value={policy[n]} onChange={(e) => set(n, e.target.value)}>
                  <option>redact</option><option>block</option></select></label>
              ))}
              <button onClick={save}>Save policy</button>
            </div>
          )}
          <div className="card">
            <table>
              <thead><tr><th>ID</th><th>Time</th><th>Status</th><th>Reason</th><th>Rules</th><th>Evidence</th></tr></thead>
              <tbody>
                {data.events.map((e) => (
                  <tr key={e.id}>
                    <td>{e.id}</td><td>{new Date(e.time).toLocaleTimeString()}</td>
                    <td className={e.status}>{e.status}</td><td>{e.reason}</td>
                    <td>{(e.rule_ids || []).join(", ")}</td><td>{e.evidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
