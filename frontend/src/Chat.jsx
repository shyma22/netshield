import React, { useState } from "react";
import { api } from "./api.js";

const session = Math.random().toString(36).slice(2);

export default function Chat() {
  const [key, setKey] = useState("");
  const [prompt, setPrompt] = useState("");
  const [file, setFile] = useState(null);
  const [log, setLog] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function send() {
    setBusy(true);
    setError("");
    try {
      let options;
      if (file) {
        const form = new FormData();
        form.append("file", file);
        form.append("prompt", prompt || "Summarize this document.");
        form.append("session_id", session);
        options = { method: "POST", body: form };
      } else {
        options = { method: "POST", headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ prompt, session_id: session }) };
      }
      const result = await api(file ? "/chat/upload" : "/chat", key, options);
      setLog((old) => [{ prompt: prompt || file.name, ...result }, ...old]);
      setPrompt("");
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  }

  return (
    <>
      <input type="password" placeholder="Client API key" value={key} onChange={(e) => setKey(e.target.value)} />
      <textarea rows="3" placeholder="Ask something..." value={prompt} onChange={(e) => setPrompt(e.target.value)} />
      <div className="row">
        <input type="file" accept=".txt,.md,.pdf,.docx" onChange={(e) => setFile(e.target.files[0] || null)} />
        <button disabled={busy || (!prompt && !file)} onClick={send}>{busy ? "Checking..." : "Send"}</button>
      </div>
      {error && <p className="blocked">{error}</p>}
      {log.map((m) => (
        <div className="card" key={m.audit_id}>
          <b>You:</b> {m.prompt}{"\n"}
          <b>Reply:</b> {m.response}{"\n"}
          <b className={m.status}>{m.status.toUpperCase()}</b> | {m.explanation.reason} | rules:{" "}
          {m.explanation.rule_ids.join(", ") || "none"} | score {m.explanation.confidence} | {m.latency_ms} ms
          {m.explanation.evidence && `\nEvidence: ${m.explanation.evidence}`}
        </div>
      ))}
    </>
  );
}
