import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import Chat from "./Chat.jsx";
import Dashboard from "./Dashboard.jsx";
import Demo from "./Demo.jsx";
import "./style.css";

function stored(name) {
  try { return sessionStorage.getItem(name) || ""; } catch { return ""; }
}
function useKey(name) {
  const [value, setValue] = useState(() => stored(name));
  const update = (v) => {
    setValue(v);
    try { sessionStorage.setItem(name, v); } catch { /* storage may be blocked */ }
  };
  return [value, update];
}

function App() {
  const [tab, setTab] = useState("demo");
  const [clientKey, setClientKey] = useKey("ns_client");
  const [adminKey, setAdminKey] = useKey("ns_admin");
  return (
    <>
      <h1>NetShield</h1>
      <div className="row">
        <button className={tab === "demo" ? "on" : ""} onClick={() => setTab("demo")}>Live demo</button>
        <button className={tab === "chat" ? "on" : ""} onClick={() => setTab("chat")}>Demo chatbot</button>
        <button className={tab === "admin" ? "on" : ""} onClick={() => setTab("admin")}>Admin dashboard</button>
        <span style={{ flex: 1 }} />
        {tab === "admin"
          ? <input type="password" placeholder="Admin API key" value={adminKey} onChange={(e) => setAdminKey(e.target.value)} />
          : <input type="password" placeholder="Client API key" value={clientKey} onChange={(e) => setClientKey(e.target.value)} />}
      </div>
      {tab === "demo" && <Demo clientKey={clientKey} />}
      {tab === "chat" && <Chat clientKey={clientKey} />}
      {tab === "admin" && <Dashboard adminKey={adminKey} />}
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
