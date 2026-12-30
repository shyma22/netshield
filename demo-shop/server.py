"""A pretend online shop that uses NetShield, the way a real client company would.

This is NOT part of NetShield. It is a separate website with its own small server. The server holds the
NetShield client key, so the visitor's browser never sees it, and forwards chat messages to NetShield.

Run:   uvicorn server:app --port 9000
"""
import os
import re
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

NETSHIELD = os.getenv("NETSHIELD_URL", "http://localhost:8000").rstrip("/")
KEY = os.getenv("NETSHIELD_CLIENT_KEY", "dev-client-key")  # must equal CLIENT_API_KEY on NetShield
HERE = Path(__file__).parent

app = FastAPI(title="Demo shop")


class Msg(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    visitor_id: str = Field(max_length=64)


class Who(BaseModel):
    visitor_id: str = Field(max_length=64)


def session_for(visitor_id: str) -> str:
    """One NetShield session per visitor. Strip odd characters so the id stays short and tidy."""
    return "shop-" + re.sub(r"[^A-Za-z0-9_-]", "", visitor_id)[:50]


def call(path: str, payload: dict):
    try:
        return httpx.post(f"{NETSHIELD}{path}", headers={"x-api-key": KEY}, json=payload, timeout=130)
    except httpx.HTTPError:
        return None


@app.post("/api/chat")
def chat(m: Msg):
    r = call("/chat", {"prompt": m.text, "session_id": session_for(m.visitor_id)})
    if r is None:
        return JSONResponse({"reply": "Our assistant is offline right now. Please try again soon.",
                             "status": "error"}, status_code=503)
    if r.status_code != 200:
        # 401 = wrong key, 502 = NetShield cannot reach the model. Never show internals to shoppers.
        return JSONResponse({"reply": "Sorry, I couldn't answer that just now.", "status": "error",
                             "detail": r.status_code}, status_code=502)
    data = r.json()
    return {"reply": data["response"], "status": data["status"],
            "reason": data["explanation"]["reason"], "audit_id": data["audit_id"]}


@app.post("/api/reset")
def reset(w: Who):
    call("/chat/reset", {"session_id": session_for(w.visitor_id)})
    return {"status": "reset"}


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
