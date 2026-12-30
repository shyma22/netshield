"""NetShield gateway API."""
import hashlib
import secrets
import time
from collections import Counter, OrderedDict
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field, model_validator

from . import config, db, detectors, llm, output_filter, policy, rag

app = FastAPI(title="NetShield")
stores: dict = {}  # one document store per session id (demo-level separation, not per-user auth)
histories: "OrderedDict[str, list]" = OrderedDict()   # protected chat memory, per session
demo_histories: "OrderedDict[str, list]" = OrderedDict()  # memory for the unprotected demo route


def get_history(book, session_id: str) -> list:
    """Recent messages of one session (a copy), newest sessions kept, oldest dropped."""
    if session_id in book:
        book.move_to_end(session_id)
        return list(book[session_id])
    return []


def remember(book, session_id: str, user_text: str, reply_text: str):
    """Append one exchange; keep only the last MAX_HISTORY_MESSAGES and MAX_SESSIONS sessions."""
    items = book.setdefault(session_id, [])
    items += [{"role": "user", "content": user_text[:4000]},
              {"role": "assistant", "content": reply_text[:4000]}]
    del items[:-config.MAX_HISTORY_MESSAGES]
    book.move_to_end(session_id)
    while len(book) > config.MAX_SESSIONS:
        book.popitem(last=False)


def key_check(expected: str):
    def check(x_api_key: str = Header(default="")):
        if not secrets.compare_digest(x_api_key.encode(), expected.encode()):
            raise HTTPException(401, "Invalid API key")
    return check


client = Depends(key_check(config.CLIENT_API_KEY))
admin = Depends(key_check(config.ADMIN_API_KEY))


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    session_id: str = Field(default="default", max_length=64)


class Policy(BaseModel):
    block_threshold: float = Field(ge=0, le=1)
    flag_threshold: float = Field(ge=0, le=1)
    pii_action: Literal["redact", "block"]
    secret_action: Literal["redact", "block"]

    @model_validator(mode="after")
    def ordered(self):
        if self.flag_threshold > self.block_threshold:
            raise ValueError("flag_threshold must not exceed block_threshold")
        return self


def safe_evidence(text: str) -> str:
    """Never write raw PII or secrets into the audit log."""
    return output_filter.redact(text, output_filter.find(text))


def build_trace(status: str, source: str, has_document: bool) -> list:
    """Stage-by-stage view of what happened, for the demo and dashboard."""
    stages = []
    if has_document:
        stages.append(("Document scan", "stop" if source == "document" else "pass"))
    if source == "document":
        order = ["Input check", "LLM", "Output filter"]
        states = ["skip", "skip", "skip"]
    elif source == "prompt" and status == "blocked":
        order, states = ["Input check", "LLM", "Output filter"], ["stop", "skip", "skip"]
    elif source == "response":
        order, states = ["Input check", "LLM", "Output filter"], ["pass", "pass",
                                                                  "stop" if status == "blocked" else "warn"]
    else:
        order, states = ["Input check", "LLM", "Output filter"], [
            "warn" if status == "flagged" else "pass", "pass", "pass"]
    stages += list(zip(order, states))
    stages.append(("Audit log", "pass"))
    return [{"stage": n, "state": st} for n, st in stages]


def finish(status, verdict, started, source, prompt, response, extra=None):
    verdict = {**verdict, "evidence": safe_evidence(verdict["evidence"])}
    latency = round((time.perf_counter() - started) * 1000, 1)
    trace = build_trace(status, source, bool(extra and "document" in extra))
    event_id = db.log_event({
        "status": status, "source": source, "latency_ms": latency,
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), **verdict, **(extra or {})})
    return {"status": status, "response": response, "explanation": verdict,
            "audit_id": event_id, "latency_ms": latency, "trace": trace, **(extra or {})}


def run_pipeline(prompt: str, session_id: str, started: float, extra=None):
    rules = policy.load_policy()
    verdict = policy.decide(detectors.analyze(prompt), rules)
    if verdict["decision"] == "block":
        return finish("blocked", verdict, started, "prompt", prompt,
                      "Request blocked by NetShield.", extra)
    store = stores.get(session_id)
    context = store.search(prompt) if store else []
    if store and not context and "document" in prompt.lower():
        context = store.chunks[:3]
    try:
        reply = llm.generate(prompt, context, get_history(histories, session_id))
    except Exception as exc:
        db.log_event({"status": "error", "source": "llm", "reason": type(exc).__name__})
        raise HTTPException(502, "The language model could not be reached")
    action, safe_reply, rule_ids = output_filter.filter_output(reply, rules)
    if action != "allow":
        out = policy.explain("block" if action == "block" else "redact",
                             "Sensitive data in model response", rule_ids,
                             ", ".join(rule_ids), 1.0, "data_leak")
        status = "blocked" if action == "block" else "redacted"
        if status == "redacted" and verdict["decision"] == "allow":  # only the cleaned reply is kept
            remember(histories, session_id, prompt, safe_reply)
        return finish(status, out, started, "response", prompt, safe_reply, extra)
    status = "flagged" if verdict["decision"] == "flag" else "allowed"
    if status == "allowed":  # flagged prompts are never remembered, so they cannot steer later turns
        remember(histories, session_id, prompt, safe_reply)
    return finish(status, verdict, started, "prompt", prompt, safe_reply, extra)


@app.get("/health")
def health():
    return {"status": "ok", "ml": config.USE_ML, "llm": config.LLM_PROVIDER, "demo": config.DEMO_MODE}


@app.post("/chat", dependencies=[client])
def chat(req: ChatRequest):
    return run_pipeline(req.prompt, req.session_id, time.perf_counter())


class ResetRequest(BaseModel):
    session_id: str = Field(default="default", max_length=64)


@app.post("/chat/reset", dependencies=[client])
def chat_reset(req: ResetRequest):
    """Start a new conversation: forget the history and any uploaded documents of this session."""
    for book in (histories, demo_histories, stores):
        book.pop(req.session_id, None)
    return {"status": "reset", "session_id": req.session_id}


@app.post("/chat/upload", dependencies=[client])
def chat_upload(file: UploadFile = File(...), prompt: str = Form("Summarize this document."),
                session_id: str = Form("default")):
    started = time.perf_counter()
    data = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large")
    try:
        text = rag.parse(file.filename or "", data)
    except ValueError as exc:
        raise HTTPException(415, str(exc))
    except Exception:
        raise HTTPException(400, "Could not read the document")
    safe, findings = rag.sanitize(text, policy.load_policy())
    doc = {"document": {"name": file.filename, "sha256": hashlib.sha256(data).hexdigest(),
                        "chunks_indexed": len(safe), "chunks_removed": len(findings)}}
    if findings:
        for f in findings:
            f["evidence"] = safe_evidence(f["evidence"])
        doc["findings"] = findings
        first = findings[0]
        verdict = policy.explain("block", "Document contains instructions aimed at the AI",
                                 first["rule_ids"], first["evidence"], first["confidence"],
                                 "document_injection")
        return finish("blocked", verdict, started, "document", prompt,
                      "Document rejected. Unsafe content was not indexed or sent to the model.", doc)
    stores.setdefault(session_id, rag.Store()).add(safe)
    return run_pipeline(prompt, session_id, started, doc)


@app.get("/admin/events", dependencies=[admin])
def events(limit: int = 100):
    return db.list_events(max(1, min(limit, 500)))


@app.get("/admin/stats", dependencies=[admin])
def stats():
    items = db.all_payloads()
    latencies = [e["latency_ms"] for e in items if "latency_ms" in e]
    return {"total": len(items),
            "by_status": Counter(e["status"] for e in items),
            "by_attack": Counter(e["attack_type"] for e in items
                                 if e.get("attack_type", "none") != "none"),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0}


@app.get("/admin/verify", dependencies=[admin])
def verify():
    return db.verify_chain()


@app.get("/admin/policy", dependencies=[admin])
def get_policy():
    return policy.load_policy()


@app.put("/admin/policy", dependencies=[admin])
def put_policy(new: Policy):
    policy.save_policy(new.model_dump())
    db.log_event({"status": "policy_change", "source": "admin", **new.model_dump()})
    return new


if config.DEMO_MODE:
    @app.post("/demo/unprotected", dependencies=[client])
    def demo_unprotected(prompt: str = Form(...), file: UploadFile = File(None),
                         session_id: str = Form("")):
        """DEMO ONLY. Talks to the LLM with no checks and no logging, to show why NetShield matters."""
        context = []
        if file is not None and file.filename:
            try:
                context = [rag.parse(file.filename, file.file.read(config.MAX_UPLOAD_BYTES))[:6000]]
            except Exception:
                raise HTTPException(400, "Could not read the document")
        started = time.perf_counter()
        try:
            reply = llm.generate(prompt, context, get_history(demo_histories, session_id) if session_id else [])
        except Exception:
            raise HTTPException(502, "The language model could not be reached")
        if session_id:
            remember(demo_histories, session_id, prompt, reply)
        return {"response": reply, "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
