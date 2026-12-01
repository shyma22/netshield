import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import Chat from "./Chat.jsx";
import Dashboard from "./Dashboard.jsx";
import "./style.css";

function App() {
  const [tab, setTab] = useState("chat");
  return (
    <>
      <h1>NetShield</h1>
      <div className="row">
        <button onClick={() => setTab("chat")}>Demo chatbot</button>
        <button onClick={() => setTab("admin")}>Admin dashboard</button>
      </div>
      {tab === "chat" ? <Chat /> : <Dashboard />}
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
