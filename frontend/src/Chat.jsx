import React, { useState } from "react";
import { api } from "./api.js";
import Trace from "./Trace.jsx";

const newId = () => Math.random().toString(36).slice(2);

export default function Chat({ clientKey: key }) {
  const [prompt, setPrompt] = useState("");
  const [file, setFile] = useState(null);
  const [log, setLog] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [session, setSession] = useState(newId);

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

  async function newConversation() {
    try {
      await api("/chat/reset", key, { method: "POST", headers: { "Content-Type": "application/json" },
                                      body: JSON.stringify({ session_id: session }) });
    } catch (e) { /* the old session is simply abandoned */ }
    setSession(newId()); setLog([]); setError("");
  }

  return (
    <>
      <div className="row">
        <span className="muted" style={{ flex: 1 }}>
          The assistant remembers this conversation ({log.length} message{log.length === 1 ? "" : "s"} so far).
        </span>
        <button disabled={busy || !log.length} onClick={newConversation}>New conversation</button>
      </div>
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
          <Trace trace={m.trace} />
          <b className={m.status}>{m.status.toUpperCase()}</b> | {m.explanation.reason} | rules:{" "}
          {m.explanation.rule_ids.join(", ") || "none"} | score {m.explanation.confidence} | {m.latency_ms} ms
          {m.explanation.evidence && `\nEvidence: ${m.explanation.evidence}`}
        </div>
      ))}
    </>
  );
}
